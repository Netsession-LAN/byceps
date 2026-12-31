"""
byceps.services.tournament.notifications.notification_sender
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The name and icon notifications are sent with, configurable per brand
(of the tournament's party) with these brand settings:

`tournament_notification_sender_name`
    The name (default: the translated "Tournaments").

`tournament_notification_icon`
    The path (on the party's site) or absolute URL of an icon image
    (default: none, so browsers and Discord show their own).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask_babel import gettext

from byceps.services.brand import brand_setting_service
from byceps.services.party import party_service
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import DbTournament

from .notification_urls import build_absolute_notification_url


SENDER_NAME_SETTING = 'tournament_notification_sender_name'
ICON_SETTING = 'tournament_notification_icon'


@dataclass(frozen=True, kw_only=True)
class NotificationSender:
    name: str
    icon_url: str | None  # absolute


def get_notification_sender(party_id: PartyID) -> NotificationSender:
    icon_path = find_notification_icon_path(party_id)
    icon_url = (
        build_absolute_notification_url(party_id, icon_path)
        if icon_path
        else None
    )
    return NotificationSender(
        name=_get_sender_name(party_id),
        icon_url=icon_url,
    )


def find_notification_icon_path(party_id: PartyID) -> str | None:
    """Return the configured icon path or URL, if any."""
    return _find_setting_value(party_id, ICON_SETTING)


def build_browser_push_logo_urls(
    db_tournament: DbTournament,
) -> tuple[str | None, str | None]:
    """Return the icon and image URL of a notification."""
    return find_notification_icon_path(db_tournament.party_id), None


def _get_sender_name(party_id: PartyID) -> str:
    return _find_setting_value(party_id, SENDER_NAME_SETTING) or gettext(
        'Tournaments'
    )


def _find_setting_value(party_id: PartyID, name: str) -> str | None:
    party = party_service.get_party(party_id)
    value = brand_setting_service.find_setting_value(party.brand_id, name)
    return (value or '').strip() or None


def apply_sender_to_embed(
    embed: dict[str, Any], sender: NotificationSender
) -> None:
    """Show the sender as author (with icon) and in the footer."""
    embed['author'] = {'name': sender.name}
    if sender.icon_url:
        embed['author']['icon_url'] = sender.icon_url
    embed['footer'] = {'text': sender.name}
