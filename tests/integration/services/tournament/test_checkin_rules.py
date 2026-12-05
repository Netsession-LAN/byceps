"""
One rule for checking in, for players and admins: never once the
tournament is over, never for a participant that has left, never once
the stage has been drawn; players only in the window, admins also
outside of it while the tournament is running.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from byceps.database import db
from byceps.services.tournament import checkin_service, team_captain_service
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    CheckinState,
    ParticipantStatus,
    StageType,
)
from byceps.util.uuid import generate_uuid7

from .race_helpers import count_ok, errors, run_at_once
from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _create_team_duel,
    _generate_matches,
    _give_tickets,
    _make_users,
    _publish,
    _register_with_tickets,
)


NOT_OPEN = 'Der Check-in ist gerade nicht geöffnet.'
DRAWN = 'Der Check-in ist vorbei: Die Matches sind ausgelost.'
DRAFT_ONLY_OPEN = (
    'Im Entwurf lässt sich nur einchecken, solange der Check-in geöffnet ist.'
)
OVER = 'Abgeschlossene oder abgesagte Turniere lassen sich nicht ändern.'


@pytest.fixture
def solo(admin_app, party, admin_user, make_user, make_ticket_category):
    """A draft solo duel of three players with one stage."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'checkin-rule-', 'NS Checkin Rule'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'SE',
        {'include_consolation_final': False},
    )
    players = _make_users(make_user, 'NS_CheckinRule_', 3)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    return tournament, stage, players


def _set_window(tournament_id, open_offset_min, close_offset_min) -> None:
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(
            checkin_open_at=now + timedelta(minutes=open_offset_min),
            checkin_close_at=now + timedelta(minutes=close_offset_min),
        )
    )
    db.session.commit()


def _participant_id(tournament_id, user):
    return db.session.scalar(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament_id, user_id=user.id
        )
    )


def _admin_check_in(party, tournament, participant_id, admin_user, value=True):
    return checkin_service.set_checkin_by_admin(
        party.id, tournament.id, participant_id, value, admin_user
    )


def _audit_count(participant_id) -> int:
    return db.session.scalar(
        select(func.count(DbTournamentAuditLog.id))
        .filter_by(object_id=participant_id)
        .filter(DbTournamentAuditLog.action.like('participant_checked_in%'))
    )


def _draw(party, tournament, stage, players, admin_user) -> None:
    """Check in the first two players, close the window and draw."""
    _set_window(tournament.id, -5, 10)
    for player in players[:2]:
        assert checkin_service.check_in(party.id, tournament.id, player).is_ok()
    _set_window(tournament.id, -15, -1)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)


def test_in_a_draft_admins_check_in_only_while_the_window_is_open(
    party, admin_user, solo
):
    tournament, _, players = solo
    participant_id = _participant_id(tournament.id, players[0])

    _set_window(tournament.id, 30, 60)
    refused = _admin_check_in(party, tournament, participant_id, admin_user)
    assert refused.unwrap_err() == DRAFT_ONLY_OPEN

    _set_window(tournament.id, -5, 60)
    checked_in = _admin_check_in(party, tournament, participant_id, admin_user)
    assert checked_in.unwrap().checkin_state == CheckinState.checked_in


def test_while_running_admins_check_in_outside_the_window_players_not(
    party, admin_user, solo
):
    tournament, _, players = solo
    _publish(party.id, tournament.id, admin_user)
    participant_id = _participant_id(tournament.id, players[0])

    for offsets in ((30, 60), (-30, -5)):  # before and after the window
        _set_window(tournament.id, *offsets)
        refused = checkin_service.check_in(party.id, tournament.id, players[0])
        assert refused.unwrap_err() == NOT_OPEN
        assert _admin_check_in(
            party, tournament, participant_id, admin_user
        ).is_ok()
        assert _admin_check_in(
            party, tournament, participant_id, admin_user, False
        ).is_ok()


def test_nobody_checks_in_once_the_stage_has_been_drawn(
    party, admin_user, solo
):
    tournament, stage, players = solo
    _publish(party.id, tournament.id, admin_user)
    _draw(party, tournament, stage, players, admin_user)
    checked_in_id = _participant_id(tournament.id, players[0])
    missed_id = _participant_id(tournament.id, players[2])

    revoke = _admin_check_in(
        party, tournament, checked_in_id, admin_user, False
    )
    late = _admin_check_in(party, tournament, missed_id, admin_user)
    _set_window(tournament.id, -5, 10)  # the window is open again
    by_player = checkin_service.check_in(party.id, tournament.id, players[2])

    assert revoke.unwrap_err() == DRAWN
    assert late.unwrap_err() == DRAWN
    assert by_player.unwrap_err() == DRAWN
    db.session.expire_all()
    assert db.session.get(DbTournamentParticipant, missed_id).checkin_state == (
        CheckinState.missed.value
    )


def test_a_participant_that_has_left_is_not_checked_in(party, admin_user, solo):
    tournament, _, players = solo
    participant_id = _participant_id(tournament.id, players[0])
    _set_window(tournament.id, -5, 60)
    db.session.execute(
        update(DbTournamentParticipant)
        .where(DbTournamentParticipant.id == participant_id)
        .values(status=ParticipantStatus.dropped.value)
    )
    db.session.commit()

    by_admin = _admin_check_in(party, tournament, participant_id, admin_user)
    by_player = checkin_service.check_in(party.id, tournament.id, players[0])

    assert (
        by_admin.unwrap_err() == 'Der Teilnehmer wurde bereits zurückgezogen.'
    )
    assert by_player.unwrap_err() == (
        'Du bist für dieses Turnier nicht angemeldet.'
    )


@pytest.mark.parametrize('status', ['closed', 'canceled'])
def test_nobody_checks_in_once_the_tournament_is_over(
    party, admin_user, solo, status
):
    tournament, _, players = solo
    _set_window(tournament.id, -5, 60)
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=status)
    )
    db.session.commit()
    participant_id = _participant_id(tournament.id, players[0])

    by_admin = _admin_check_in(party, tournament, participant_id, admin_user)
    by_player = checkin_service.check_in(party.id, tournament.id, players[0])

    assert by_admin.unwrap_err() == OVER
    assert by_player.unwrap_err() == OVER


def test_a_forming_team_is_told_about_the_drawing_first(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'checkin-team-',
        'NS Checkin Team',
        team_size=2,
        substitute_count=0,
    )
    captain = _make_users(make_user, 'NS_CheckinCaptain_', 1)[0]
    _give_tickets(party.id, [captain], make_ticket_category)
    assert team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Forming'
    ).is_ok()
    _set_window(tournament.id, -5, 60)

    not_ready = checkin_service.check_in(party.id, tournament.id, captain)
    assert not_ready.unwrap_err() == (
        'Das Team ist noch nicht bereit und kann nicht einchecken.'
    )

    stage = _create_stage(
        party.id, tournament.id, admin_user, StageType.single_elimination, 'SE'
    )
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status='live')
    )
    db.session.commit()
    _draw_into(stage, tournament.id)

    drawn = checkin_service.check_in(party.id, tournament.id, captain)
    assert drawn.unwrap_err() == DRAWN


def _draw_into(stage, tournament_id) -> None:
    """Put the forming team into a match of the stage, as a draw does."""
    participant_id = db.session.scalar(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament_id
        )
    )
    match = DbTournamentMatch(
        generate_uuid7(), tournament_id, stage.id, 1, 1, datetime.utcnow()
    )
    db.session.add(match)
    db.session.flush()
    db.session.add(
        DbTournamentMatchSlot(
            generate_uuid7(), match.id, 1, participant_id=participant_id
        )
    )
    db.session.commit()


def test_repeating_a_check_in_changes_nothing(party, admin_user, solo):
    tournament, _, players = solo
    _set_window(tournament.id, -5, 60)
    participant_id = _participant_id(tournament.id, players[0])

    first = checkin_service.check_in(party.id, tournament.id, players[0])
    second = checkin_service.check_in(party.id, tournament.id, players[0])
    by_admin = _admin_check_in(party, tournament, participant_id, admin_user)

    assert first.is_ok()
    assert second.is_ok()
    assert by_admin.is_ok()
    assert _audit_count(participant_id) == 1


def test_a_check_in_by_player_and_admin_at_once_is_logged_once(
    admin_app, party, admin_user, solo
):
    """Both passed "not checked in yet" and both logged it."""
    tournament, _, players = solo
    _set_window(tournament.id, -5, 60)
    participant_id = _participant_id(tournament.id, players[0])

    outcomes = run_at_once(
        admin_app,
        [
            lambda: checkin_service.check_in(
                party.id, tournament.id, players[0]
            ),
            lambda: _admin_check_in(
                party, tournament, participant_id, admin_user
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert _audit_count(participant_id) == 1
