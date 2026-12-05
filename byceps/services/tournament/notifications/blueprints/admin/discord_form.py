"""
byceps.services.tournament.notifications.blueprints.admin.discord_form
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The Discord form of a tournament and the check of its forum image.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from byceps.services.tournament.notifications.forms import DiscordConfigForm
from byceps.services.tournament.notifications.logo_discord_forum_images import (
    get_discord_forum_image_choices,
    is_known_discord_forum_image_url,
)
from byceps.services.tournament.notifications.models import (
    TournamentDiscordSettings,
)

from .event_choices import DISCORD_DM_EVENT_CHOICES, DISCORD_FORUM_EVENT_CHOICES


def build_discord_config_form(
    formdata: Any = None, *, data: Any = None
) -> DiscordConfigForm:
    """Return the Discord form with its choices set."""
    form = DiscordConfigForm(formdata, data=data)
    form.discord_forum_image_url.choices = [
        ('', gettext('No Discord forum image selected'))
    ] + get_discord_forum_image_choices()
    form.event_mask.choices = DISCORD_FORUM_EVENT_CHOICES
    form.discord_dm_event_mask.choices = DISCORD_DM_EVENT_CHOICES
    return form


def build_discord_form_for_settings(
    settings: TournamentDiscordSettings,
    default_dm_event_mask: list[str],
) -> DiscordConfigForm:
    """Return the Discord form filled with the tournament's settings.

    Without a direct message event selection of its own, the tournament's
    selection is preset with the party's default events.
    """
    return build_discord_config_form(
        data={
            'discord_enabled': settings.discord_enabled,
            'forum_channel_id': settings.discord_forum_channel_id,
            'discord_forum_image_url': settings.discord_forum_image_url or '',
            'applied_tag_ids': ', '.join(settings.discord_applied_tag_ids),
            'event_mask': settings.discord_event_mask,
            'discord_dm_enabled': settings.discord_dm_enabled,
            'discord_dm_event_mask': (
                settings.discord_dm_event_mask or default_dm_event_mask
            ),
        },
    )


def is_invalid_discord_forum_image_url(
    discord_forum_image_url: str | None,
) -> bool:
    """Return true if a Discord forum image was selected that is unknown."""
    return bool(
        discord_forum_image_url
        and not is_known_discord_forum_image_url(discord_forum_image_url)
    )
