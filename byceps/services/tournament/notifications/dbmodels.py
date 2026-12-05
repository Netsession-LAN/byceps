"""
byceps.services.tournament.notifications.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import _UploadedAssetMixin
from byceps.services.tournament.models import TournamentID
from byceps.services.user.models import UserID

from .models import (
    BrowserPushOutboxID,
    BrowserPushOutboxStatus,
    BrowserPushSubscriptionID,
    DiscordDmOutboxID,
    DiscordDmOutboxStatus,
    DiscordDmSubscriptionID,
    DiscordForumImageAssetID,
    DiscordOutboxID,
    DiscordOutboxStatus,
)


class DbTournamentDiscordSettings(db.Model):
    """The Discord settings of a tournament.

    A tournament without a row has the default settings (Discord off).
    """

    __tablename__ = 'tournament_discord_settings'

    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid, ForeignKey('tournaments.id'), primary_key=True
    )
    discord_enabled: Mapped[bool]
    discord_forum_channel_id: Mapped[str | None] = mapped_column(UnicodeText)
    discord_forum_image_url: Mapped[str | None] = mapped_column(UnicodeText)
    discord_thread_id: Mapped[str | None] = mapped_column(UnicodeText)
    discord_applied_tag_ids: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(JSONB), default=list
    )
    discord_event_mask: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(JSONB), default=list
    )
    discord_dm_enabled: Mapped[bool]
    discord_dm_event_mask: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(JSONB), default=list
    )

    def __init__(self, tournament_id: TournamentID) -> None:
        self.tournament_id = tournament_id
        self.discord_enabled = False
        self.discord_forum_channel_id = None
        self.discord_forum_image_url = None
        self.discord_thread_id = None
        self.discord_applied_tag_ids = []
        self.discord_event_mask = []
        self.discord_dm_enabled = False
        self.discord_dm_event_mask = []


class _NotificationOutboxMixin:
    """Columns shared by the notification delivery outboxes."""

    notification_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey('tournament_notifications.id', ondelete='CASCADE'),
        index=True,
    )
    status: Mapped[str] = mapped_column(UnicodeText, index=True)
    attempt_count: Mapped[int]
    next_attempt_at: Mapped[datetime | None]
    last_error: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def _init_outbox(
        self,
        outbox_id,
        notification_id: UUID,
        status: str,
        created_at: datetime,
    ) -> None:
        self.id = outbox_id
        self.notification_id = notification_id
        self.status = status
        self.attempt_count = 0
        self.next_attempt_at = None
        self.last_error = None
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentDiscordForumImageAsset(_UploadedAssetMixin, db.Model):
    __tablename__ = 'tournament_discord_forum_image_assets'
    __table_args__ = (UniqueConstraint('party_id', 'filename'),)

    id: Mapped[DiscordForumImageAssetID] = mapped_column(Uuid, primary_key=True)


class DbTournamentNotification(db.Model):
    __tablename__ = 'tournament_notifications'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    kind: Mapped[str] = mapped_column(UnicodeText)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict
    )
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime]

    def __init__(
        self,
        notification_id: UUID,
        tournament_id: TournamentID,
        user_id: UserID,
        kind: str,
        payload_json: dict[str, Any],
        created_at: datetime,
    ) -> None:
        self.id = notification_id
        self.tournament_id = tournament_id
        self.user_id = user_id
        self.kind = kind
        self.payload_json = payload_json
        self.read_at = None
        self.created_at = created_at


class DbTournamentDiscordDmConfig(db.Model):
    __tablename__ = 'tournament_discord_dm_config'

    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), primary_key=True
    )
    enabled: Mapped[bool]
    application_id: Mapped[str | None] = mapped_column(UnicodeText)
    bot_token_encrypted: Mapped[str | None] = mapped_column(UnicodeText)
    default_event_mask: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(JSONB), default=list
    )
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        party_id: PartyID,
        created_at: datetime,
        *,
        enabled: bool = False,
        application_id: str | None = None,
        bot_token_encrypted: str | None = None,
        default_event_mask: list[str] | None = None,
    ) -> None:
        self.party_id = party_id
        self.enabled = enabled
        self.application_id = application_id
        self.bot_token_encrypted = bot_token_encrypted
        self.default_event_mask = list(default_event_mask or [])
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentBrowserPushConfig(db.Model):
    __tablename__ = 'tournament_browser_push_config'

    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), primary_key=True
    )
    enabled: Mapped[bool]
    vapid_public_key: Mapped[str | None] = mapped_column(UnicodeText)
    vapid_private_key_encrypted: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        party_id: PartyID,
        created_at: datetime,
        *,
        enabled: bool = False,
        vapid_public_key: str | None = None,
        vapid_private_key_encrypted: str | None = None,
    ) -> None:
        self.party_id = party_id
        self.enabled = enabled
        self.vapid_public_key = vapid_public_key
        self.vapid_private_key_encrypted = vapid_private_key_encrypted
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentBrowserPushSubscription(db.Model):
    __tablename__ = 'tournament_browser_push_subscriptions'
    __table_args__ = (UniqueConstraint('party_id', 'endpoint'),)

    id: Mapped[BrowserPushSubscriptionID] = mapped_column(
        Uuid, primary_key=True
    )
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    endpoint: Mapped[str] = mapped_column(UnicodeText)
    endpoint_p256dh: Mapped[str] = mapped_column(UnicodeText)
    endpoint_auth: Mapped[str] = mapped_column(UnicodeText)
    user_agent: Mapped[str | None] = mapped_column(UnicodeText)
    enabled: Mapped[bool]
    last_seen_at: Mapped[datetime]
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        subscription_id: BrowserPushSubscriptionID,
        party_id: PartyID,
        user_id: UserID,
        endpoint: str,
        endpoint_p256dh: str,
        endpoint_auth: str,
        created_at: datetime,
        *,
        user_agent: str | None = None,
        enabled: bool = True,
    ) -> None:
        self.id = subscription_id
        self.party_id = party_id
        self.user_id = user_id
        self.endpoint = endpoint
        self.endpoint_p256dh = endpoint_p256dh
        self.endpoint_auth = endpoint_auth
        self.user_agent = user_agent
        self.enabled = enabled
        self.last_seen_at = created_at
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentDiscordDmSubscription(db.Model):
    __tablename__ = 'tournament_discord_dm_subscriptions'
    __table_args__ = (UniqueConstraint('party_id', 'user_id'),)

    id: Mapped[DiscordDmSubscriptionID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    enabled: Mapped[bool]
    last_seen_at: Mapped[datetime]
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        subscription_id: DiscordDmSubscriptionID,
        party_id: PartyID,
        user_id: UserID,
        created_at: datetime,
        *,
        enabled: bool = True,
    ) -> None:
        self.id = subscription_id
        self.party_id = party_id
        self.user_id = user_id
        self.enabled = enabled
        self.last_seen_at = created_at
        self.created_at = created_at
        self.updated_at = created_at


class DbTournamentBrowserPushOutbox(_NotificationOutboxMixin, db.Model):
    __tablename__ = 'tournament_browser_push_outbox'
    __table_args__ = (UniqueConstraint('notification_id'),)

    id: Mapped[BrowserPushOutboxID] = mapped_column(Uuid, primary_key=True)

    def __init__(
        self,
        outbox_id: BrowserPushOutboxID,
        notification_id: UUID,
        created_at: datetime,
    ) -> None:
        self._init_outbox(
            outbox_id,
            notification_id,
            BrowserPushOutboxStatus.pending.value,
            created_at,
        )


class DbTournamentDiscordDmOutbox(_NotificationOutboxMixin, db.Model):
    __tablename__ = 'tournament_discord_dm_outbox'
    __table_args__ = (UniqueConstraint('notification_id'),)

    id: Mapped[DiscordDmOutboxID] = mapped_column(Uuid, primary_key=True)

    def __init__(
        self,
        outbox_id: DiscordDmOutboxID,
        notification_id: UUID,
        created_at: datetime,
    ) -> None:
        self._init_outbox(
            outbox_id,
            notification_id,
            DiscordDmOutboxStatus.pending.value,
            created_at,
        )


class DbTournamentDiscordOutbox(db.Model):
    __tablename__ = 'tournament_discord_outbox'

    id: Mapped[DiscordOutboxID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    event_name: Mapped[str] = mapped_column(UnicodeText, index=True)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict
    )
    status: Mapped[str] = mapped_column(UnicodeText, index=True)
    attempt_count: Mapped[int]
    next_attempt_at: Mapped[datetime | None]
    last_error: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        outbox_id: DiscordOutboxID,
        tournament_id: TournamentID,
        event_name: str,
        payload_json: dict[str, Any],
        created_at: datetime,
    ) -> None:
        self.id = outbox_id
        self.tournament_id = tournament_id
        self.event_name = event_name
        self.payload_json = payload_json
        self.status = DiscordOutboxStatus.pending.value
        self.attempt_count = 0
        self.next_attempt_at = None
        self.last_error = None
        self.created_at = created_at
        self.updated_at = created_at
