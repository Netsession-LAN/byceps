"""
byceps.services.tournament.notifications.discord_dm_api
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Calls to the Discord API for direct messages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from flask_babel import gettext
import httpx

from .discord_dm_service import DISCORD_DM_TIMEOUT_SECONDS
from .discord_forum_api import DISCORD_API_BASE_URL


@dataclass(frozen=True, kw_only=True)
class DiscordDm:
    application_id: str
    bot_token: str
    discord_user_id: str
    payload: dict[str, Any]


def send_discord_dm(dm: DiscordDm) -> None:
    if not dm.application_id.strip():
        raise ValueError(gettext('Discord application ID is missing.'))

    headers = {
        'Authorization': f'Bot {dm.bot_token}',
        'Content-Type': 'application/json',
        'User-Agent': f'BYCEPS/{dm.application_id}',
    }

    with httpx.Client(
        base_url=DISCORD_API_BASE_URL,
        timeout=DISCORD_DM_TIMEOUT_SECONDS,
        headers=headers,
    ) as client:
        dm_response = client.post(
            '/users/@me/channels',
            json={'recipient_id': dm.discord_user_id},
        )
        dm_response.raise_for_status()
        channel_id = str(dm_response.json().get('id') or '').strip()
        if not channel_id:
            raise ValueError(
                gettext('Discord DM channel could not be created.')
            )

        message_response = client.post(
            f'/channels/{channel_id}/messages',
            json=dm.payload,
        )
        message_response.raise_for_status()
