"""
byceps.services.tournament.notifications.notification_manual
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Manual tournament notifications sent by an admin.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import (
    TournamentID,
)
from byceps.services.tournament.models import AuditObject
from byceps.services.tournament.service_helpers import (
    append_audit_log,
)
from byceps.services.tournament.site_paths import (
    build_site_tournament_overview_path,
)
from byceps.services.tournament.tournament_queries import (
    find_db_tournament_for_party,
)
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result

from .browser_push_service import (
    get_active_browser_push_subscription_recipients_for_tournament,
    is_browser_push_enabled_for_party,
)
from .discord_service import (
    enqueue_discord_event,
)
from .discord_settings_service import is_discord_forum_event_selected
from .notification_append import (
    append_notification,
)


@dataclass(frozen=True, kw_only=True)
class ManualNotification:
    """A notification an admin writes to the participants."""

    title: str
    body: str
    target_url: str | None = None


@dataclass(frozen=True, kw_only=True)
class ManualNotificationChannels:
    """The channels a manual notification is sent through."""

    browser_push: bool
    discord_forum: bool


@dataclass(frozen=True, kw_only=True)
class ManualNotificationDispatchResult:
    channels: ManualNotificationChannels
    recipient_user_count: int
    subscription_count: int


def send_manual_tournament_notification(
    party_id: PartyID,
    tournament_id: TournamentID,
    initiator: User,
    notification: ManualNotification,
) -> Result[ManualNotificationDispatchResult, str]:
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    notification = _normalize_manual_notification(notification)
    error = _validate_manual_notification_input(notification)
    if error is not None:
        return Err(error)

    channels = _get_manual_notification_channels(db_tournament)
    if not (channels.browser_push or channels.discord_forum):
        return Err(
            gettext(
                'Neither browser notifications nor the Discord forum are '
                'available for this tournament.'
            )
        )

    return Ok(
        _dispatch_manual_notification(
            db_tournament, initiator, notification, channels
        )
    )


def _get_manual_notification_channels(
    db_tournament: DbTournament,
) -> ManualNotificationChannels:
    return ManualNotificationChannels(
        browser_push=is_browser_push_enabled_for_party(db_tournament.party_id),
        discord_forum=is_discord_forum_event_selected(
            db_tournament, 'manual_announcement'
        ),
    )


def _dispatch_manual_notification(
    db_tournament: DbTournament,
    initiator: User,
    notification: ManualNotification,
    channels: ManualNotificationChannels,
) -> ManualNotificationDispatchResult:
    """Notify the subscribed participants and post to the forum, as far
    as these channels are available."""
    recipients, subscription_count = _get_browser_push_recipients(
        db_tournament, channels
    )
    result = ManualNotificationDispatchResult(
        channels=channels,
        recipient_user_count=len(recipients),
        subscription_count=subscription_count,
    )

    now = datetime.utcnow()
    payload = _build_manual_notification_payload(db_tournament, notification)
    _append_manual_announcement_notifications(
        db_tournament.id, recipients, payload, now
    )
    _append_manual_notification_audit_log(
        initiator, db_tournament.id, notification, result, now
    )
    if channels.discord_forum:
        enqueue_discord_event(
            db_tournament.party_id,
            db_tournament.id,
            event_name='manual_announcement',
            payload=dict(payload),
        )

    db.session.commit()
    return result


def _get_browser_push_recipients(
    db_tournament: DbTournament, channels: ManualNotificationChannels
) -> tuple[set[UserID], int]:
    """Return the participants with an active browser subscription and
    the number of their subscriptions."""
    if not channels.browser_push:
        return set(), 0

    return get_active_browser_push_subscription_recipients_for_tournament(
        db_tournament.party_id, db_tournament.id
    )


def _build_manual_notification_payload(
    db_tournament: DbTournament, notification: ManualNotification
) -> dict[str, Any]:
    return {
        'title': notification.title,
        'body': notification.body,
        'url': _resolve_manual_notification_url(
            notification.target_url, db_tournament.slug
        ),
    }


def _append_manual_notification_audit_log(
    initiator: User,
    tournament_id: TournamentID,
    notification: ManualNotification,
    result: ManualNotificationDispatchResult,
    created_at: datetime,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='manual_notification_sent',
        payload={
            'title': notification.title,
            'body': notification.body,
            'target_url': notification.target_url,
            'browser_push': result.channels.browser_push,
            'discord_forum': result.channels.discord_forum,
            'recipient_user_count': result.recipient_user_count,
            'subscription_count': result.subscription_count,
        },
        created_at=created_at,
    )


def _normalize_manual_notification(
    notification: ManualNotification,
) -> ManualNotification:
    return ManualNotification(
        title=notification.title.strip(),
        body=notification.body.strip(),
        target_url=_normalize_manual_notification_target_url(
            notification.target_url
        ),
    )


def _validate_manual_notification_input(
    notification: ManualNotification,
) -> str | None:
    """Return the first validation error message, or `None` if valid."""
    target_url = notification.target_url
    if not notification.title:
        return gettext('Please enter a title.')
    if not notification.body:
        return gettext('Please enter a message.')
    if target_url is not None and not target_url.startswith('/'):
        return gettext('The target address must be relative and start with /.')
    return None


def _append_manual_announcement_notifications(
    tournament_id: TournamentID,
    recipients: set[UserID],
    payload: dict[str, Any],
    created_at: datetime,
) -> None:
    for user_id in recipients:
        append_notification(
            tournament_id=tournament_id,
            user_id=user_id,
            kind='manual_announcement',
            payload=dict(payload),
            created_at=created_at,
        )


def _normalize_manual_notification_target_url(
    target_url: str | None,
) -> str | None:
    return (target_url or '').strip() or None


def _resolve_manual_notification_url(
    target_url: str | None, tournament_slug: str
) -> str:
    return target_url or build_site_tournament_overview_path(tournament_slug)
