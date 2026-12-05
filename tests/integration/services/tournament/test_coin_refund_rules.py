"""
Coin refunds by the rules: before the start always, after the
start without an own match by the refund policy, after an own match
and after a disqualification never; a team not ready at the start is
withdrawn and refunded; a participant who is already withdrawn
cannot be removed or disqualified again.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    checkin_service,
    coin_service,
    match_queries,
    participant_admin_service,
    team_captain_service,
    team_invite_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    MatchState,
    ParticipantDisqualification,
    ParticipantStatus,
    StageType,
)

from .service_test_helpers import (
    _admin_report,
    _assign_party_ticket_to_user,
    _coins,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_coin_team_tournament,
    _make_users,
    _publish,
    _register_with_tickets,
)

from tests.helpers import generate_token


COST = 3
START_COINS = 10
UNTIL_START = 'until_start'
UNTIL_FIRST_MATCH = 'until_first_match'
ALL_MEMBERS = CoinChargeMode.all_members


@pytest.fixture
def make_coin_field(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    """Return a factory: a solo duel (3 coins) with four players and a
    single elimination stage."""
    assert coin_service.configure_coin_settings(
        party.id,
        admin_user,
        enabled=True,
        default_coin_amount=START_COINS,
        ticket_category_coin_amounts={},
    ).is_ok()

    def _make(policy, **fields):
        tournament = _create_solo_duel(
            party.id,
            admin_user,
            'tournament-refund-',
            'NS Refund',
            coin_cost=COST,
            coin_refund_policy=CoinRefundPolicy(policy),
            **fields,
        )
        stage = _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.single_elimination,
            'Main Bracket',
        )
        players = _make_users(make_user, 'NS_Refund_', 4)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        return tournament, stage, players

    return _make


def _participant_id(tournament, user):
    return db.session.scalar(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament.id, user_id=user.id
        )
    )


def _remove(party, tournament, user, admin_user):
    return participant_admin_service.remove_participant_by_admin(
        party.id,
        tournament.id,
        _participant_id(tournament, user),
        admin_user,
        comment='Gone',
    )


def _disqualify(party, tournament, user, admin_user):
    return participant_admin_service.disqualify_participant(
        party.id,
        tournament.id,
        _participant_id(tournament, user),
        admin_user,
        ParticipantDisqualification(reason_code='rules', comment='Cheated'),
    )


def _start(party, tournament, stage, admin_user):
    _publish(party.id, tournament.id, admin_user)
    return _generate_matches(party.id, tournament.id, stage.id, admin_user)


def _play_first_match(party, tournament, matches, admin_user):
    """Let slot 1 win the first match of round 1; return its players."""
    match = next(match for match in matches if match.round_no == 1)
    assert _admin_report(
        party.id, tournament.id, match, admin_user, 1, generate_token()
    ).is_ok()
    return match


def _player_of(tournament, match, players, slot_no=None):
    """The player in the slot (or in the only occupied slot)."""
    slots = match_queries.get_match_slots({match.id})[match.id]
    participant_id = next(
        s.participant_id
        for s in slots
        if s.participant_id is not None and slot_no in {None, s.slot_no}
    )
    return next(
        p for p in players if _participant_id(tournament, p) == participant_id
    )


@pytest.mark.parametrize('policy', [UNTIL_START, UNTIL_FIRST_MATCH])
def test_a_removal_in_draft_refunds(party, admin_user, make_coin_field, policy):
    tournament, _, players = make_coin_field(policy)

    assert _remove(party, tournament, players[0], admin_user).is_ok()

    assert _coins(party, players[0]) == START_COINS


@pytest.mark.parametrize(
    ('policy', 'expected'),
    [(UNTIL_START, START_COINS - COST), (UNTIL_FIRST_MATCH, START_COINS)],
)
def test_a_removal_after_the_start_before_an_own_match(
    party, admin_user, make_coin_field, policy, expected
):
    tournament, stage, players = make_coin_field(policy)
    _start(party, tournament, stage, admin_user)

    assert _remove(party, tournament, players[0], admin_user).is_ok()

    assert _coins(party, players[0]) == expected


@pytest.mark.parametrize('policy', [UNTIL_FIRST_MATCH, UNTIL_START])
def test_a_removal_after_an_own_match_does_not_refund(
    party, admin_user, make_coin_field, policy
):
    tournament, stage, players = make_coin_field(policy)
    matches = _start(party, tournament, stage, admin_user)
    match = _play_first_match(party, tournament, matches, admin_user)
    winner = _player_of(tournament, match, players, 1)

    assert _remove(party, tournament, winner, admin_user).is_ok()

    assert _coins(party, winner) == START_COINS - COST


def test_a_bye_is_no_own_match(party, admin_user, make_coin_field):
    tournament, stage, players = make_coin_field(UNTIL_FIRST_MATCH)
    # Three players: one of them gets a bye.
    assert _remove(party, tournament, players[3], admin_user).is_ok()
    _start(party, tournament, stage, admin_user)
    bye = next(
        match
        for match in match_queries.get_matches_for_tournament(
            party.id, tournament.id
        )
        if match.round_no == 1 and match.state == MatchState.completed
    )
    player = _player_of(tournament, bye, players)

    assert _remove(party, tournament, player, admin_user).is_ok()

    assert _coins(party, player) == START_COINS


@pytest.mark.parametrize('when', ['draft', 'live'])
def test_a_disqualification_never_refunds(
    party, admin_user, make_coin_field, when
):
    tournament, stage, players = make_coin_field(UNTIL_FIRST_MATCH)
    if when == 'live':
        _start(party, tournament, stage, admin_user)

    assert _disqualify(party, tournament, players[0], admin_user).is_ok()

    assert _coins(party, players[0]) == START_COINS - COST


@pytest.mark.parametrize('action', [_remove, _disqualify])
def test_a_withdrawn_participant_cannot_be_dropped_again(
    party, admin_user, make_coin_field, action
):
    tournament, stage, players = make_coin_field(UNTIL_FIRST_MATCH)
    _start(party, tournament, stage, admin_user)
    assert _remove(party, tournament, players[0], admin_user).is_ok()

    result = action(party, tournament, players[0], admin_user)

    assert result.is_err()
    assert result.unwrap_err() == 'Der Teilnehmer wurde bereits zurückgezogen.'
    assert _coins(party, players[0]) == START_COINS


def test_the_status_of_a_withdrawn_participant_cannot_be_set(
    party, admin_user, make_coin_field
):
    tournament, _, players = make_coin_field(UNTIL_FIRST_MATCH)
    assert _remove(party, tournament, players[0], admin_user).is_ok()

    result = participant_admin_service.set_participant_status(
        party.id,
        tournament.id,
        _participant_id(tournament, players[0]),
        ParticipantStatus.ready,
        admin_user,
    )

    assert result.is_err()
    assert _participant_status(tournament, players[0]) == 'dropped'


def _participant_status(tournament, user) -> str:
    return db.session.scalar(
        select(DbTournamentParticipant.status).filter_by(
            tournament_id=tournament.id, user_id=user.id
        )
    )


@pytest.mark.parametrize(
    ('policy', 'expected'),
    [(UNTIL_START, START_COINS - COST), (UNTIL_FIRST_MATCH, START_COINS)],
)
def test_a_missed_check_in_refunds_by_the_policy(
    party, admin_user, make_coin_field, policy, expected
):
    """Who missed the check-in is refunded as the refund policy says."""
    now = datetime.utcnow()
    tournament, stage, players = make_coin_field(
        policy,
        checkin_open_at=now - timedelta(minutes=10),
        checkin_close_at=now + timedelta(minutes=50),
        starts_at=now + timedelta(hours=1),
    )
    for player in players[1:]:
        assert checkin_service.set_checkin_by_admin(
            party.id,
            tournament.id,
            _participant_id(tournament, player),
            True,
            admin_user,
        ).is_ok()
    _close_checkin_window(tournament)

    _start(party, tournament, stage, admin_user)

    assert _coins(party, players[0]) == expected
    assert _coins(party, players[1]) == START_COINS - COST


def _close_checkin_window(tournament) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(checkin_close_at=datetime.utcnow() - timedelta(minutes=1))
    )
    db.session.commit()


def test_a_team_not_ready_at_the_start_is_withdrawn_and_refunded(
    party, admin_user, make_user, make_ticket_category
):
    """A team that is not ready at the start leaves the field and gets
    its coins back."""
    tournament, team, captain, _ = _make_coin_team_tournament(
        party, admin_user, make_user, make_ticket_category, ALL_MEMBERS
    )
    _set_ready(party, tournament, team, captain)
    other_captain = _make_second_team(
        party, tournament, admin_user, make_user, make_ticket_category
    )
    lonely_captain = _make_lonely_team(
        party, tournament, make_user, make_ticket_category
    )
    _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )

    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()

    lonely_status = db.session.scalar(
        select(DbTournamentParticipant.status).filter_by(
            tournament_id=tournament.id, manager_user_id=lonely_captain.id
        )
    )
    assert lonely_status == 'dropped'
    assert _coins(party, lonely_captain) == START_COINS
    assert _coins(party, other_captain) == START_COINS - COST


def _make_second_team(party, tournament, admin_user, make_user, make_ticket):
    captain = make_user('NS_CoinCap2_' + generate_token())
    mate = make_user('NS_CoinMate2_' + generate_token())
    for player in (captain, mate):
        _assign_party_ticket_to_user(party.id, player, make_ticket)
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Second Team'
    ).unwrap()
    invite_code = db.session.scalar(
        select(DbTournamentParticipant.invite_code).filter_by(id=team.id)
    )
    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, invite_code, mate
    ).is_ok()
    _set_ready(party, tournament, team, captain)
    return captain


def _set_ready(party, tournament, team, captain) -> None:
    assert team_captain_service.set_managed_team_ready_state(
        party.id, tournament.id, team.id, captain, ready=True
    ).is_ok()


def _make_lonely_team(party, tournament, make_user, make_ticket):
    captain = make_user('NS_CoinLonely_' + generate_token())
    _assign_party_ticket_to_user(party.id, captain, make_ticket)
    team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Lonely Team'
    ).unwrap()
    return captain
