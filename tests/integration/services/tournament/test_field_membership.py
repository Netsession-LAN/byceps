"""
Extensions can keep registered participants out of the field, take
registrations beyond the participant limit and complete the field
before it is drawn. Without them, nothing changes.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    checkin_ending,
    checkin_service,
    field_membership,
    generation_participants,
    participant_admin_service,
    participant_state,
    registration_service,
    seed_service,
    team_captain_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _create_team_duel,
    _generate_matches,
    _give_tickets,
    _make_users,
    _publish,
    _register_users,
)


@pytest.fixture
def hooks(monkeypatch):
    """Start without any field hooks; return the lists to put them in."""
    lists = {
        name: []
        for name in [
            '_field_filters',
            '_overflow_handlers',
            '_closing_handlers',
            '_manager_checks',
        ]
    }
    for name, value in lists.items():
        monkeypatch.setattr(field_membership, name, value)
    return lists


@pytest.fixture
def players(party, make_user, make_ticket_category):
    users = _make_users(make_user, 'NS_Field_', 3)
    _give_tickets(party.id, users, make_ticket_category)
    return users


def _solo_tournament(party, admin_user, **fields):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-field-', 'NS Field', **fields
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        {'include_consolation_final': False},
    )
    return tournament, stage


def _participant_ids(party_id, tournament_id) -> list:
    return [
        participant.id
        for participant in tournament_queries.get_participants_for_tournament(
            party_id, tournament_id
        )
    ]


def _keep_out(hooks, participant_ids) -> None:
    hooks['_field_filters'].append(lambda tournament_ids: set(participant_ids))


# without hooks


def test_without_hooks_the_statement_stays_as_it_is(admin_app, hooks):
    statement = select(DbTournamentParticipant)

    assert field_membership.filter_field(statement, {'any'}) is statement
    assert field_membership.get_participant_ids_outside_field({'any'}) == set()
    assert not field_membership.is_field_managed_by_extension('any')


def test_without_hooks_a_full_tournament_refuses(
    admin_app, hooks, party, admin_user, players
):
    tournament, _ = _solo_tournament(party, admin_user, participant_limit=2)
    _register_users(party.id, tournament.id, players[:2])

    result = registration_service.register_user(
        party.id, tournament.id, players[2]
    )

    assert result.unwrap_err() == 'Das Turnier ist voll.'


# field filter


def test_participants_outside_the_field_are_not_counted_or_drawn(
    admin_app, hooks, party, admin_user, players
):
    tournament, stage = _solo_tournament(party, admin_user)
    _register_users(party.id, tournament.id, players)
    all_ids = _participant_ids(party.id, tournament.id)
    kept_out = all_ids[2]
    _keep_out(hooks, [kept_out])

    assert _participant_ids(party.id, tournament.id) == all_ids[:2]
    assert (
        participant_state.count_active_participants_for_tournament(
            party.id, tournament.id
        )
        == 2
    )
    assert (
        participant_admin_service.get_active_participant_counts_for_tournaments(
            party.id, {tournament.id}
        )
        == {tournament.id: 2}
    )
    assert kept_out not in {
        db_participant.id
        for db_participant in seed_service._get_active_db_participants(
            tournament.id
        )
    }
    generation = generation_participants.get_stage_generation_participants(
        party.id, tournament.id, stage.id
    )
    assert kept_out not in {
        participant.id for participant in generation.unwrap()
    }
    assert not field_membership.is_in_field(tournament.id, kept_out)
    assert field_membership.is_in_field(tournament.id, all_ids[0])
    assert [
        participant.id
        for participant in tournament_queries.get_participants_for_tournament(
            party.id, tournament.id, include_outside_field=True
        )
    ] == all_ids


def test_participants_outside_the_field_count_against_no_limit(
    admin_app, hooks, party, admin_user, players
):
    tournament, _ = _solo_tournament(party, admin_user, participant_limit=2)
    _register_users(party.id, tournament.id, players[:2])
    _keep_out(hooks, [_participant_ids(party.id, tournament.id)[0]])

    result = registration_service.register_user(
        party.id, tournament.id, players[2]
    )

    assert result.is_ok()


def test_checkin_counts_leave_them_out(
    admin_app, hooks, party, admin_user, players
):
    tournament, _ = _solo_tournament(party, admin_user)
    _register_users(party.id, tournament.id, players)
    _open_checkin(tournament.id)
    tournament = tournament_service.find_tournament_for_party(
        party.id, tournament.id
    )
    _keep_out(hooks, [_participant_ids(party.id, tournament.id)[2]])

    assert checkin_service.count_checkins(tournament) == (0, 2)


# registrations beyond the limit


def test_overflow_handler_takes_the_registration(
    admin_app, hooks, party, admin_user, players
):
    tournament, _ = _solo_tournament(party, admin_user, participant_limit=2)
    _register_users(party.id, tournament.id, players[:2])
    taken = _add_overflow_handler(hooks, accepts=True)

    result = registration_service.register_user(
        party.id, tournament.id, players[2]
    )

    assert taken == [(tournament.id, result.unwrap().id)]


def test_overflow_handler_is_not_asked_below_the_limit(
    admin_app, hooks, party, admin_user, players
):
    tournament, _ = _solo_tournament(party, admin_user, participant_limit=3)
    taken = _add_overflow_handler(hooks, accepts=True)

    _register_users(party.id, tournament.id, players)

    assert taken == []


def test_overflow_handler_that_declines_leaves_the_refusal(
    admin_app, hooks, party, admin_user, players
):
    tournament, _ = _solo_tournament(party, admin_user, participant_limit=2)
    _register_users(party.id, tournament.id, players[:2])
    taken = _add_overflow_handler(hooks, accepts=False)

    result = registration_service.register_user(
        party.id, tournament.id, players[2]
    )

    assert result.unwrap_err() == 'Das Turnier ist voll.'
    assert taken == []
    assert participant_state.is_registration_full(tournament, 2)


def test_overflow_handler_takes_a_new_team(
    admin_app, hooks, party, admin_user, players
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-field-team-',
        'NS Field Team',
        team_size=2,
        substitute_count=0,
        participant_limit=2,
    )
    for captain, name in zip(players[:2], ['Alpha', 'Beta'], strict=True):
        assert team_captain_service.create_team_for_captain(
            party.id, tournament.id, captain, name
        ).is_ok()
    taken = _add_overflow_handler(hooks, accepts=True)

    result = team_captain_service.create_team_for_captain(
        party.id, tournament.id, players[2], 'Gamma'
    )

    assert taken == [(tournament.id, result.unwrap().id)]


def test_full_tournament_with_an_overflow_handler_takes_registrations(
    admin_app, hooks, party, admin_user
):
    tournament, _ = _solo_tournament(party, admin_user, participant_limit=2)
    assert participant_state.is_registration_full(tournament, 2)

    _add_overflow_handler(hooks, accepts=True)

    assert participant_state.is_tournament_full(tournament, 2)
    assert not participant_state.is_registration_full(tournament, 2)


# closing the field


def test_field_is_closed_before_the_draw(
    admin_app, hooks, party, admin_user, players
):
    tournament, stage = _solo_tournament(party, admin_user)
    _register_users(party.id, tournament.id, players[:2])
    _publish(party.id, tournament.id, admin_user)
    closed = []
    hooks['_closing_handlers'].append(lambda t: closed.append(t.id))

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert closed == [tournament.id]


def test_field_is_closed_when_the_checkin_is_ended(
    admin_app, hooks, party, admin_user, players
):
    tournament, _ = _solo_tournament(party, admin_user)
    _register_users(party.id, tournament.id, players[:2])
    _open_checkin(tournament.id)
    closed = []
    hooks['_closing_handlers'].append(lambda t: closed.append(t.id))

    result = checkin_ending.end_checkin_now(party.id, tournament.id, admin_user)

    assert result.is_ok()
    assert closed == [tournament.id]


# extensions that decide who takes part


def test_field_manager_check(admin_app, hooks):
    hooks['_manager_checks'].append(lambda tournament_id: tournament_id == 'a')

    assert field_membership.is_field_managed_by_extension('a')
    assert not field_membership.is_field_managed_by_extension('b')


# helpers


def _add_overflow_handler(hooks, *, accepts: bool) -> list:
    taken = []
    hooks['_overflow_handlers'].append(
        field_membership.RegistrationOverflowHandler(
            accepts=lambda tournament: accepts,
            take=lambda tournament, participant_id: taken.append(
                (tournament.id, participant_id)
            ),
        )
    )
    return taken


def _open_checkin(tournament_id) -> None:
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(
            checkin_open_at=now - timedelta(minutes=5),
            checkin_close_at=now + timedelta(minutes=30),
        )
    )
    db.session.commit()
