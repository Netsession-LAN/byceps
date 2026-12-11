"""
byceps.services.tournament.notifications.discord_dm_outbox
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Discord direct message delivery: processing the outbox, message payloads, test message.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from flask_babel import force_locale, gettext
import httpx
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from byceps.database import db
from byceps.services.external_accounts import external_accounts_service
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.user.models import UserID
from byceps.util.l10n import get_default_locale
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentDiscordDmConfig,
    DbTournamentDiscordDmOutbox,
    DbTournamentNotification,
)
from .discord_dm_payloads import (
    _build_discord_dm_message_payload,
    _build_test_discord_dm_message_payload,
)
from .discord_dm_api import DiscordDm, send_discord_dm
from .discord_dm_service import (
    decrypt_discord_dm_bot_token,
    DISCORD_DM_MAX_ATTEMPTS,
    is_missing_discord_dm_table_error,
)
from .models import DiscordDmOutboxStatus
from .outbox_processing import process_outbox_rows


def process_discord_dm_outbox(*, limit: int = 50) -> int:
    # There is no request (and thus no user locale) in the worker, so
    # render the texts in the default locale.
    with force_locale(get_default_locale()):
        return _process_discord_dm_outbox(limit)


def _process_discord_dm_outbox(limit: int) -> int:
    now = datetime.utcnow()
    try:
        db_rows = _load_due_discord_dm_outbox_rows(now, limit)
    except DBAPIError as exc:
        if is_missing_discord_dm_table_error(exc):
            db.session.rollback()
            return 0
        raise

    process_outbox_rows(
        db_rows,
        _deliver_discord_dm_outbox_row,
        _mark_discord_dm_outbox_dead_letter,
        now,
        outbox_name='discord_dm',
    )
    db.session.commit()
    return len(db_rows)


def _load_due_discord_dm_outbox_rows(now: datetime, limit: int):
    return db.session.scalars(
        select(DbTournamentDiscordDmOutbox)
        .filter(
            DbTournamentDiscordDmOutbox.status.in_(
                [
                    DiscordDmOutboxStatus.pending.value,
                    DiscordDmOutboxStatus.failed.value,
                ]
            )
        )
        .filter(
            (DbTournamentDiscordDmOutbox.next_attempt_at.is_(None))
            | (DbTournamentDiscordDmOutbox.next_attempt_at <= now)
        )
        .order_by(DbTournamentDiscordDmOutbox.created_at.asc())
        .limit(limit)
    ).all()


def _deliver_discord_dm_outbox_row(
    db_row: DbTournamentDiscordDmOutbox, now: datetime
) -> None:
    """Send one notification as Discord DM, or schedule a retry
    (temporary problem) or give up (dead letter)."""
    notification_and_tournament = _get_discord_dm_notification_and_tournament(
        db_row, now
    )
    if notification_and_tournament is None:
        return

    db_notification, db_tournament = notification_and_tournament

    db_config = db.session.get(
        DbTournamentDiscordDmConfig, db_tournament.party_id
    )
    if not _is_discord_dm_config_complete(db_config):
        _mark_discord_dm_outbox_dead_letter(
            db_row, gettext('The Discord DM configuration is incomplete.'), now
        )
        return

    bot_token = decrypt_discord_dm_bot_token(db_config.bot_token_encrypted)
    if not bot_token:
        _mark_discord_dm_outbox_dead_letter(
            db_row, gettext('No valid Discord bot token configured.'), now
        )
        return

    discord_user_id = _find_discord_user_id(db_notification.user_id)
    if not discord_user_id:
        _mark_discord_dm_outbox_dead_letter(
            db_row,
            gettext('The recipient has no connected Discord account.'),
            now,
        )
        return

    payload = _build_discord_dm_message_payload(db_tournament, db_notification)

    _send_discord_dm_for_outbox_row(
        db_row,
        DiscordDm(
            application_id=db_config.application_id,
            bot_token=bot_token,
            discord_user_id=discord_user_id,
            payload=payload,
        ),
        now,
    )


def _get_discord_dm_notification_and_tournament(
    db_row: DbTournamentDiscordDmOutbox, now: datetime
) -> tuple[DbTournamentNotification, DbTournament] | None:
    """Return the notification of the row and its tournament, or mark the
    row as dead letter if one of them is gone."""
    db_notification = db.session.get(
        DbTournamentNotification, db_row.notification_id
    )
    if db_notification is None:
        _mark_discord_dm_outbox_dead_letter(
            db_row, 'Unknown notification.', now
        )
        return None

    db_tournament = db.session.get(DbTournament, db_notification.tournament_id)
    if db_tournament is None:
        _mark_discord_dm_outbox_dead_letter(
            db_row, 'Unknown tournament for Discord-DM outbox item.', now
        )
        return None

    return db_notification, db_tournament


def _send_discord_dm_for_outbox_row(
    db_row: DbTournamentDiscordDmOutbox,
    dm: DiscordDm,
    now: datetime,
) -> None:
    try:
        send_discord_dm(dm)
    except httpx.HTTPError as exc:
        _schedule_discord_dm_outbox_retry(
            db_row,
            gettext(
                'Discord DM request failed: %(error)s',
                error=type(exc).__name__,
            ),
            now,
        )
        return
    except ValueError as exc:
        _mark_discord_dm_outbox_dead_letter(db_row, str(exc), now)
        return

    db_row.status = DiscordDmOutboxStatus.sent.value
    db_row.next_attempt_at = None
    db_row.last_error = None


def _is_discord_dm_config_complete(
    db_config: DbTournamentDiscordDmConfig | None,
) -> bool:
    return not (
        db_config is None
        or not db_config.enabled
        or not db_config.application_id
        or not db_config.bot_token_encrypted
    )


def _find_discord_user_id(user_id: UserID) -> str | None:
    connected_account = external_accounts_service.find_connected_external_account_for_user_and_service(
        user_id, 'discord'
    )
    return (
        connected_account.external_id if connected_account is not None else None
    )


def send_test_discord_dm(
    party_id: PartyID,
    user_id: UserID,
) -> Result[None, str]:
    db_config = db.session.get(DbTournamentDiscordDmConfig, party_id)
    if db_config is None or not db_config.enabled:
        return Err(gettext('Discord direct messages are not enabled.'))

    if not db_config.application_id or not db_config.bot_token_encrypted:
        return Err(gettext('The Discord DM configuration is incomplete.'))

    return _send_test_discord_dm_with_config(party_id, user_id, db_config)


def _send_test_discord_dm_with_config(
    party_id: PartyID,
    user_id: UserID,
    db_config: DbTournamentDiscordDmConfig,
) -> Result[None, str]:
    discord_user_id = _find_discord_user_id(user_id)
    if not discord_user_id:
        return Err(
            gettext('Your user account has no connected Discord account.')
        )

    bot_token = decrypt_discord_dm_bot_token(db_config.bot_token_encrypted)
    if not bot_token:
        return Err(gettext('No valid Discord bot token configured.'))

    payload = _build_test_discord_dm_message_payload(party_id)

    try:
        send_discord_dm(
            DiscordDm(
                application_id=db_config.application_id,
                bot_token=bot_token,
                discord_user_id=discord_user_id,
                payload=payload,
            )
        )
    except httpx.HTTPError as exc:
        return Err(
            gettext(
                'Discord DM request failed: %(error)s',
                error=type(exc).__name__,
            )
        )
    except ValueError as exc:
        return Err(str(exc))

    return Ok(None)


def _mark_discord_dm_outbox_dead_letter(
    db_row: DbTournamentDiscordDmOutbox,
    reason: str,
    now: datetime,
) -> None:
    db_row.status = DiscordDmOutboxStatus.dead_letter.value
    db_row.next_attempt_at = None
    db_row.last_error = reason[:500]
    db_row.updated_at = now


def _schedule_discord_dm_outbox_retry(
    db_row: DbTournamentDiscordDmOutbox,
    reason: str,
    now: datetime,
) -> None:
    if db_row.attempt_count >= DISCORD_DM_MAX_ATTEMPTS:
        _mark_discord_dm_outbox_dead_letter(
            db_row,
            gettext(
                'Delivery failed repeatedly. Last error: %(reason)s',
                reason=reason,
            ),
            now,
        )
        return

    backoff_minutes = 2 ** min(db_row.attempt_count, 6)
    db_row.status = DiscordDmOutboxStatus.failed.value
    db_row.next_attempt_at = now + timedelta(minutes=backoff_minutes)
    db_row.last_error = reason[:500]
    db_row.updated_at = now
