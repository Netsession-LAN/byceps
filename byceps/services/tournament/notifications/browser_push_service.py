"""
byceps.services.tournament.notifications.browser_push_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Browser push: configuration (VAPID keys), subscriptions and recipients.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.models import TournamentID
from byceps.services.user.models import UserID

from .browser_push_config import (
    configure_browser_push as configure_browser_push,
    get_browser_push_config as get_browser_push_config,
    get_browser_push_public_key_for_party as get_browser_push_public_key_for_party,
    is_browser_push_enabled_for_party as is_browser_push_enabled_for_party,
    is_missing_browser_push_table_error as is_missing_browser_push_table_error,
)
from .browser_push_keys import (
    decrypt_browser_push_private_key as decrypt_browser_push_private_key,
)
from .dbmodels import (
    DbTournamentBrowserPushOutbox,
    DbTournamentBrowserPushSubscription,
    DbTournamentNotification,
)
from .notification_recipients import (
    get_active_user_ids_for_tournament,
)


BROWSER_PUSH_SUPPORTED_NOTIFICATION_KINDS = {
    'tournament_live',
    'tournament_closed',
    'tournament_canceled',
    'checkin_open',
    'manual_announcement',
    'match_ready',
    'flatout2_host_assigned',
    'result_submitted',
    'schedule_changed',
    'dispute_opened',
    'chat_message_posted',
    'waitlist_released',
}


BROWSER_PUSH_MAX_ATTEMPTS = 5


def has_active_browser_push_subscription_for_user(
    party_id: PartyID, user_id: UserID
) -> bool:
    return (
        count_active_browser_push_subscriptions_for_user(party_id, user_id) > 0
    )


def count_active_browser_push_subscriptions_for_user(
    party_id: PartyID, user_id: UserID
) -> int:
    try:
        count = db.session.scalar(
            select(
                db.func.count(DbTournamentBrowserPushSubscription.id)
            ).filter_by(party_id=party_id, user_id=user_id, enabled=True)
        )
    except DBAPIError as exc:
        if is_missing_browser_push_table_error(exc):
            db.session.rollback()
            return 0
        raise
    return int(count or 0)


def count_browser_push_subscribed_participants_for_tournament(
    party_id: PartyID, tournament_id: TournamentID
) -> int:
    user_ids, _subscription_count = (
        get_active_browser_push_subscription_recipients_for_tournament(
            party_id, tournament_id
        )
    )
    return len(user_ids)


def get_active_browser_push_subscription_recipients_for_tournament(
    party_id: PartyID,
    tournament_id: TournamentID,
) -> tuple[set[UserID], int]:
    user_ids = get_active_user_ids_for_tournament(tournament_id)
    if not user_ids:
        return set(), 0

    try:
        rows = db.session.execute(
            select(DbTournamentBrowserPushSubscription.user_id)
            .filter_by(
                party_id=party_id,
                enabled=True,
            )
            .filter(DbTournamentBrowserPushSubscription.user_id.in_(user_ids))
        ).all()
    except DBAPIError as exc:
        if is_missing_browser_push_table_error(exc):
            db.session.rollback()
            return set(), 0
        raise

    subscribed_user_ids = {user_id for (user_id,) in rows}
    return subscribed_user_ids, len(rows)


def get_browser_push_subscribed_user_ids_for_tournament(
    party_id: PartyID, tournament_id: TournamentID
) -> set[UserID]:
    user_ids = get_active_user_ids_for_tournament(tournament_id)
    if not user_ids:
        return set()

    try:
        rows = db.session.scalars(
            select(DbTournamentBrowserPushSubscription.user_id)
            .filter_by(party_id=party_id, enabled=True)
            .filter(DbTournamentBrowserPushSubscription.user_id.in_(user_ids))
            .distinct()
        ).all()
    except DBAPIError as exc:
        if is_missing_browser_push_table_error(exc):
            db.session.rollback()
            return set()
        raise

    return set(rows)


def get_recent_browser_push_outbox_entries_for_tournament(
    tournament_id: TournamentID,
    *,
    limit: int = 40,
) -> list[dict[str, Any]]:
    try:
        rows = db.session.execute(
            select(
                DbTournamentBrowserPushOutbox,
                DbTournamentNotification,
            )
            .join(
                DbTournamentNotification,
                DbTournamentNotification.id
                == DbTournamentBrowserPushOutbox.notification_id,
            )
            .filter(DbTournamentNotification.tournament_id == tournament_id)
            .order_by(DbTournamentBrowserPushOutbox.created_at.desc())
            .limit(limit)
        ).all()
    except DBAPIError as exc:
        if is_missing_browser_push_table_error(exc):
            db.session.rollback()
            return []
        raise

    entries = []
    for db_outbox, db_notification in rows:
        entries.append(
            _build_browser_push_outbox_entry(db_outbox, db_notification)
        )

    return entries


def _build_browser_push_outbox_entry(
    db_outbox: DbTournamentBrowserPushOutbox,
    db_notification: DbTournamentNotification,
) -> dict[str, Any]:
    payload = dict(db_notification.payload_json or {})
    return {
        'notification_id': db_notification.id,
        'user_id': db_notification.user_id,
        'kind': db_notification.kind,
        'title': _clean_browser_push_payload_text(payload, 'title'),
        'body': _clean_browser_push_payload_text(payload, 'body'),
        'status': db_outbox.status,
        'attempt_count': db_outbox.attempt_count,
        'next_attempt_at': db_outbox.next_attempt_at,
        'last_error': db_outbox.last_error,
        'created_at': db_outbox.created_at,
        'updated_at': db_outbox.updated_at,
    }


def _clean_browser_push_payload_text(
    payload: dict[str, Any], key: str
) -> str | None:
    return str(payload.get(key) or '').strip() or None
