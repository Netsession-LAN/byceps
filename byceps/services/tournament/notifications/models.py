"""
byceps.services.tournament.notifications.models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import NewType
from uuid import UUID

from byceps.services.party.models import PartyID
from byceps.services.tournament.models import TournamentID
from byceps.services.user.models import UserID


DiscordOutboxID = NewType('DiscordOutboxID', UUID)
DiscordDmSubscriptionID = NewType('DiscordDmSubscriptionID', UUID)
DiscordDmOutboxID = NewType('DiscordDmOutboxID', UUID)
BrowserPushSubscriptionID = NewType('BrowserPushSubscriptionID', UUID)
BrowserPushOutboxID = NewType('BrowserPushOutboxID', UUID)
DiscordForumImageAssetID = NewType('DiscordForumImageAssetID', UUID)


@dataclass(frozen=True, kw_only=True)
class TournamentDiscordSettings:
    tournament_id: TournamentID
    discord_enabled: bool
    discord_forum_channel_id: str | None
    discord_forum_image_url: str | None
    discord_thread_id: str | None
    discord_applied_tag_ids: list[str]
    discord_event_mask: list[str]
    discord_dm_enabled: bool
    discord_dm_event_mask: list[str]


@dataclass(frozen=True, kw_only=True)
class DiscordConfiguration:
    """Discord settings of a tournament as entered by an admin."""

    enabled: bool
    forum_channel_id: str | None
    discord_forum_image_url: str | None
    applied_tag_ids: list[str]
    event_mask: list[str]
    discord_dm_enabled: bool
    discord_dm_event_mask: list[str]


class DiscordOutboxStatus(Enum):
    pending = 'pending'
    sent = 'sent'
    failed = 'failed'
    dead_letter = 'dead_letter'


class BrowserPushOutboxStatus(Enum):
    pending = 'pending'
    sent = 'sent'
    failed = 'failed'
    dead_letter = 'dead_letter'


class DiscordDmOutboxStatus(Enum):
    pending = 'pending'
    sent = 'sent'
    failed = 'failed'
    dead_letter = 'dead_letter'


@dataclass(frozen=True, kw_only=True)
class DiscordForumImageAsset:
    id: DiscordForumImageAssetID
    party_id: PartyID
    filename: str
    label: str
    url_path: str
    uploaded_by_user_id: UserID
    created_at: datetime


@dataclass(frozen=True, kw_only=True)
class BrowserPushConfig:
    party_id: PartyID
    enabled: bool
    vapid_public_key: str | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, kw_only=True)
class BrowserPushSubscriptionData:
    """What a browser sends when it subscribes to push messages."""

    endpoint: str
    endpoint_p256dh: str
    endpoint_auth: str
    user_agent: str | None = None


@dataclass(frozen=True, kw_only=True)
class DiscordDmConfig:
    party_id: PartyID
    enabled: bool
    application_id: str | None
    default_event_mask: list[str]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, kw_only=True)
class DiscordDmConfigUpdate:
    """Discord DM settings of a party as entered by an admin."""

    enabled: bool
    application_id: str | None
    bot_token: str | None
    default_event_mask: list[str]
