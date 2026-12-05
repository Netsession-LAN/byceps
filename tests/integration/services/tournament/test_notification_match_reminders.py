"""
An admin reminds the participants of a ready match: the notification
"match ready" goes to both sides again, once per short interval.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import timedelta

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
)
from byceps.services.tournament.models import StageType
from byceps.services.tournament.notifications import match_reminders
from byceps.services.tournament.notifications.browser_push_outbox_message import (
    build_browser_push_message_payload,
)
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentNotification,
)

from .service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


JUST_REMINDED = (
    'Die Teilnehmer dieses Matches wurden gerade erinnert. Bitte warte '
    'einen Moment.'
)
NOT_READY = (
    'Erinnern lassen sich nur die Teilnehmer eines spielbereiten Matches.'
)


def _make_match(party, admin_user, make_user, make_ticket_category):
    """Return a tournament with two players and their ready match."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-remind-', 'NS Remind'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        {'include_consolation_final': False},
    )
    players = _make_users(make_user, 'NS_Remind_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament, matches[0], players


def _remind(tournament, match, admin_user):
    return match_reminders.remind_match_participants(
        tournament.party_id, tournament.id, match.id, admin_user
    )


def _reminders(match) -> list[DbTournamentNotification]:
    return [
        db_notification
        for db_notification in db.session.scalars(
            select(DbTournamentNotification).filter_by(kind='match_ready')
        )
        if db_notification.payload_json.get('match_id') == str(match.id)
        and db_notification.payload_json.get('reminder')
    ]


def _audit_count(match) -> int:
    return len(
        db.session.scalars(
            select(DbTournamentAuditLog).filter_by(
                object_id=match.id, action='match_reminder_sent'
            )
        ).all()
    )


def test_both_sides_are_reminded(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, match, players = _make_match(
        party, admin_user, make_user, make_ticket_category
    )

    result = _remind(tournament, match, admin_user)

    reminders = _reminders(match)
    assert result.is_ok()
    assert {n.user_id for n in reminders} == {p.id for p in players}
    assert _audit_count(match) == 1
    push = build_browser_push_message_payload(
        db.session.get(DbTournament, tournament.id), reminders[0]
    )
    assert push['renotify'] is True
    assert push['tag'] == f'tournament-match_ready-{match.id}'


def test_a_second_reminder_right_after_is_refused(
    admin_app, party, admin_user, make_user, make_ticket_category, monkeypatch
):
    tournament, match, _ = _make_match(
        party, admin_user, make_user, make_ticket_category
    )
    first = _remind(tournament, match, admin_user)

    second = _remind(tournament, match, admin_user)
    monkeypatch.setattr(match_reminders, 'REMINDER_INTERVAL', timedelta(0))
    later = _remind(tournament, match, admin_user)

    assert first.is_ok()
    assert second.unwrap_err() == JUST_REMINDED
    assert later.is_ok()
    assert len(_reminders(match)) == 4
    assert _audit_count(match) == 2


def test_only_a_ready_match_of_a_running_tournament(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, match, _ = _make_match(
        party, admin_user, make_user, make_ticket_category
    )
    _, other_match, _ = _make_match(
        party, admin_user, make_user, make_ticket_category
    )
    _complete(tournament, match, admin_user)

    completed = _remind(tournament, match, admin_user)
    foreign = match_reminders.remind_match_participants(
        party.id, tournament.id, other_match.id, admin_user
    )

    assert completed.unwrap_err() == NOT_READY
    assert foreign.unwrap_err() == 'Unbekanntes Match.'
    assert _reminders(match) == []
    assert _reminders(other_match) == []


def _complete(tournament, match, admin_user):
    assert _admin_report(
        tournament.party_id, tournament.id, match, admin_user, 1, 'remind-done'
    ).is_ok()
