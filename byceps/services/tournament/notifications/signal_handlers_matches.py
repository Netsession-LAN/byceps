"""
byceps.services.tournament.notifications.signal_handlers_matches
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Notify about match events of the tournament core (see `signal_handlers`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentMatch,
)
from byceps.services.tournament.models import Stage
from byceps.services.tournament.site_paths import build_site_match_path
from byceps.services.user.models import UserID

from .discord_payloads import build_discord_match_completed_payload
from .discord_service import enqueue_discord_event
from .notification_service import (
    append_notification_for_match_report,
    append_notifications_for_match,
    enqueue_flatout2_host_assignment_notifications,
    enqueue_match_ready_notifications,
)


def on_match_ready(sender, *, db_match: DbTournamentMatch) -> None:
    enqueue_match_ready_notifications(db_match)


def on_flatout2_match_host_assigned(
    sender, *, db_match: DbTournamentMatch
) -> None:
    enqueue_flatout2_host_assignment_notifications(db_match)


def on_match_result_reported(
    sender,
    *,
    db_match: DbTournamentMatch,
    stage: Stage,
    actor_user_id: UserID,
) -> None:
    append_notification_for_match_report(db_match, stage, actor_user_id)


def on_match_completed(
    sender,
    *,
    db_tournament: DbTournament,
    db_match: DbTournamentMatch,
    stage: Stage,
    sides: Any,
    report: Any,
) -> None:
    """Post the result to the Discord forum thread."""
    enqueue_discord_event(
        db_tournament.party_id,
        db_tournament.id,
        event_name='match_completed',
        payload=build_discord_match_completed_payload(
            db_tournament,
            db_match,
            stage,
            sides.db_slots,
            sides.db_participants_by_id,
            report.winner_slot,
            report.score_data,
            report.ranking_data,
        ),
    )


def on_match_chat_message_posted(
    sender, *, db_match: DbTournamentMatch, actor_user_id: UserID, body: str
) -> None:
    append_notifications_for_match(
        db_match,
        actor_user_id=actor_user_id,
        kind='chat_message_posted',
        payload={
            'match_id': str(db_match.id),
            'body_preview': body[:120],
            'url': _build_match_url(db_match),
        },
    )


def on_match_rescheduled(
    sender,
    *,
    db_match: DbTournamentMatch,
    actor_user_id: UserID,
    scheduled_at: datetime,
) -> None:
    append_notifications_for_match(
        db_match,
        actor_user_id=actor_user_id,
        kind='schedule_changed',
        payload={
            'match_id': str(db_match.id),
            'scheduled_at': scheduled_at.isoformat(),
            'url': _build_match_url(db_match),
        },
    )


def on_match_disputed(
    sender,
    *,
    db_match: DbTournamentMatch,
    actor_user_id: UserID,
    reason_code: str,
) -> None:
    append_notifications_for_match(
        db_match,
        actor_user_id=actor_user_id,
        kind='dispute_opened',
        payload={
            'match_id': str(db_match.id),
            'reason_code': reason_code,
            'url': _build_match_url(db_match),
        },
    )


def _build_match_url(db_match: DbTournamentMatch) -> str | None:
    db_tournament = db.session.get(DbTournament, db_match.tournament_id)
    if db_tournament is None:
        return None

    return build_site_match_path(db_tournament.slug, db_match.id)
