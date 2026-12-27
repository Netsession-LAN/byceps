"""
Waiting list: switched off, a full tournament refuses as before;
switched on, registrations beyond the limit wait outside the field and
move up when a place is free.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    field_membership,
    participant_admin_service,
    participant_state,
    registration_service,
    signals,
    team_captain_service,
    team_invite_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.models import StageType
from byceps.services.tournament.waitlist import (
    waitlist_queries,
    waitlist_service,
)
from byceps.services.tournament.waitlist.dbmodels import (
    DbTournamentWaitlist,
    DbTournamentWaitlistEntry,
)

from .service_test_helpers import (
    _create_stage,
    _create_team_duel,
    _invite_code,
    _publish,
)
from .waitlist_helpers import (
    field_ids,
    make_players,
    make_waitlist_tournament,
    participant_status,
    register,
    set_limit,
    waiting_ids,
)


@pytest.fixture
def players(party, make_user, make_ticket_category):
    return make_players(party, make_user, make_ticket_category, 4)


# switched off


def test_switched_off_a_full_tournament_refuses(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user, enabled=False)
    for player in players[:2]:
        register(party, tournament, player)

    result = registration_service.register_user(
        party.id, tournament.id, players[2]
    )

    assert result.unwrap_err() == 'Das Turnier ist voll.'
    assert not waitlist_queries.is_enabled(tournament.id)
    assert waiting_ids(tournament) == []


# the switch


def test_switch_on_and_off(admin_app, party, admin_user):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    assert waitlist_queries.is_enabled(tournament.id)

    assert waitlist_service.set_enabled(
        party.id, tournament.id, False, admin_user
    ).is_ok()

    assert not waitlist_queries.is_enabled(tournament.id)


def test_switch_only_in_draft(admin_app, party, admin_user, players):
    tournament, _ = make_waitlist_tournament(party, admin_user, enabled=False)
    for player in players[:2]:
        register(party, tournament, player)
    _publish(party.id, tournament.id, admin_user)

    result = waitlist_service.set_enabled(
        party.id, tournament.id, True, admin_user
    )

    assert result.is_err()
    assert not waitlist_queries.is_enabled(tournament.id)


def test_switch_off_only_while_nobody_waits(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    for player in players[:3]:
        register(party, tournament, player)

    result = waitlist_service.set_enabled(
        party.id, tournament.id, False, admin_user
    )

    assert result.is_err()
    assert waitlist_queries.is_enabled(tournament.id)


def test_no_waitlist_where_an_extension_manages_the_field(
    admin_app, party, admin_user, monkeypatch
):
    tournament, _ = make_waitlist_tournament(party, admin_user, enabled=False)
    monkeypatch.setattr(
        field_membership,
        '_manager_checks',
        [lambda tournament_id: tournament_id == tournament.id],
    )

    result = waitlist_service.set_enabled(
        party.id, tournament.id, True, admin_user
    )

    assert result.is_err()
    assert not waitlist_queries.is_enabled(tournament.id)


# waiting


def test_registrations_beyond_the_limit_wait_in_order(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players]

    assert field_ids(party, tournament) == entered[:2]
    assert waiting_ids(tournament) == entered[2:]
    assert waitlist_queries.find_position(tournament.id, entered[3]) == 2
    assert (
        participant_state.count_active_participants_for_tournament(
            party.id, tournament.id
        )
        == 2
    )


def test_those_waiting_stay_registered(admin_app, party, admin_user, players):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    for player in players[:3]:
        register(party, tournament, player)

    again = registration_service.register_user(
        party.id, tournament.id, players[2]
    )

    assert again.is_err()  # already registered, on the waiting list


def test_a_team_waits_and_can_still_be_completed(
    admin_app, party, admin_user, players
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-waitlist-team-',
        'NS Waitlist Team',
        team_size=2,
        substitute_count=0,
        participant_limit=2,
    )
    assert waitlist_service.set_enabled(
        party.id, tournament.id, True, admin_user
    ).is_ok()
    for captain, name in [(players[0], 'Alpha'), (players[1], 'Beta')]:
        team_captain_service.create_team_for_captain(
            party.id, tournament.id, captain, name
        ).unwrap()

    waiting = team_captain_service.create_team_for_captain(
        party.id, tournament.id, players[2], 'Gamma'
    ).unwrap()
    joined = team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, _invite_code(waiting.id), players[3]
    )

    assert waiting_ids(tournament) == [waiting.id]
    assert joined.is_ok()


# moving up before the draw


def test_a_freed_place_goes_to_the_oldest_waiting(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players]
    registered = []

    def receiver(sender, *, participant_id, **kwargs):
        registered.append(participant_id)

    with signals.participant_registered.connected_to(receiver):
        registration_service.deregister_user(
            party.id, tournament.id, players[0]
        ).unwrap()

    assert field_ids(party, tournament) == [entered[1], entered[2]]
    assert waiting_ids(tournament) == [entered[3]]
    assert registered == [entered[2]]


def test_removal_by_an_admin_frees_a_place(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players[:3]]

    participant_admin_service.remove_participant_by_admin(
        party.id, tournament.id, entered[0], admin_user, comment='Gone'
    ).unwrap()

    assert field_ids(party, tournament) == [entered[1], entered[2]]
    assert waiting_ids(tournament) == []


def test_leaving_the_waiting_list_frees_no_place(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players]

    registration_service.deregister_user(
        party.id, tournament.id, players[2]
    ).unwrap()

    assert field_ids(party, tournament) == entered[:2]
    assert waiting_ids(tournament) == [entered[3]]
    assert participant_status(entered[2]) == 'dropped'


def test_an_admin_lets_them_move_up_after_raising_the_limit(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players]
    set_limit(tournament.id, 3)

    changes = waitlist_service.promote_by_admin(
        party.id, tournament.id, admin_user
    ).unwrap()

    assert changes.promoted == [entered[2]]
    assert waiting_ids(tournament) == [entered[3]]


def test_teams_not_ready_at_the_start_free_their_places(
    admin_app, party, admin_user, players
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-waitlist-start-',
        'NS Waitlist Start',
        team_size=1,
        substitute_count=0,
        participant_limit=3,
    )
    _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        {'include_consolation_final': False},
    )
    assert waitlist_service.set_enabled(
        party.id, tournament.id, True, admin_user
    ).is_ok()
    teams = [
        team_captain_service.create_team_for_captain(
            party.id, tournament.id, player, name
        ).unwrap()
        for player, name in zip(players, 'ABCD', strict=True)
    ]
    for team, captain in zip(teams, players, strict=True):
        if team is teams[1]:
            continue
        assert team_captain_service.set_managed_team_ready_state(
            party.id, tournament.id, team.id, captain, ready=True
        ).is_ok()

    _publish(party.id, tournament.id, admin_user)

    assert participant_status(teams[1].id) == 'dropped'
    assert waiting_ids(tournament) == []
    assert set(field_ids(party, tournament)) == {
        teams[0].id,
        teams[2].id,
        teams[3].id,
    }


# deleting


def test_deleting_a_tournament_with_a_waiting_list(
    admin_app, party, admin_user, players
):
    tournament, _ = make_waitlist_tournament(party, admin_user)
    for player in players[:3]:
        register(party, tournament, player)

    result = tournament_lifecycle_service.delete_tournament(
        party.id, tournament.id, admin_user
    )

    assert result.is_ok()
    for table in DbTournamentWaitlist, DbTournamentWaitlistEntry:
        assert (
            db.session.scalar(
                select(func.count())
                .select_from(table)
                .filter_by(tournament_id=tournament.id)
            )
            == 0
        )
