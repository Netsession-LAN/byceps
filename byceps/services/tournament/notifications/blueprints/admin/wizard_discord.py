"""
byceps.services.tournament.notifications.blueprints.admin.wizard_discord
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Discord forum fields in the details step of the tournament creation
wizard (an extension of the core's wizard).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import g
from flask_babel import gettext

from byceps.services.party.models import PartyID
from byceps.services.tournament.blueprints.admin.result_helpers import (
    parse_csv,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_form_checks import (
    stripped_or_none,
)
from byceps.services.tournament.blueprints.extension_points import (
    WizardDetailsExtension,
)
from byceps.services.tournament.notifications.discord_ids import is_discord_id
from byceps.services.tournament.notifications.discord_service import (
    configure_discord,
)
from byceps.services.tournament.notifications.discord_service_validation import (
    validate_discord_applied_tag_ids,
)
from byceps.services.tournament.notifications.forms import (
    WizardDetailsDiscordFormMixin,
)
from byceps.services.tournament.notifications.models import (
    DiscordConfiguration,
)
from byceps.services.tournament.notifications.logo_discord_forum_images import (
    get_discord_forum_image_choices,
)
from byceps.util.framework.flash import flash_error
from byceps.util.result import Err, Ok, Result

from .discord_form import is_invalid_discord_forum_image_url
from .event_choices import DISCORD_FORUM_EVENT_CHOICES


def prepare_form(
    party_id: PartyID, form: Any, state: dict[str, Any], *, submitted: bool
) -> None:
    form.set_discord_forum_image_choices(get_discord_forum_image_choices())
    form.event_mask.choices = DISCORD_FORUM_EVENT_CHOICES
    if submitted:
        return

    form.discord_enabled.data = state.get('discord_enabled', False)
    form.forum_channel_id.data = state.get('discord_forum_channel_id')
    form.discord_forum_image_url.data = state.get('discord_forum_image_url')
    form.applied_tag_ids.data = ', '.join(
        state.get('discord_applied_tag_ids') or []
    )
    form.event_mask.data = state.get('discord_event_mask') or []


def parse_form(party_id: PartyID, form: Any) -> Result[dict[str, Any], str]:
    """Check the Discord fields; return the wizard state values."""
    discord_enabled = bool(form.discord_enabled.data)
    discord_forum_image_url = stripped_or_none(
        form.discord_forum_image_url.data
    )
    discord_event_mask = list(form.event_mask.data or [])

    if is_invalid_discord_forum_image_url(discord_forum_image_url):
        return Err(gettext('The selected Discord forum image is invalid.'))

    error = _get_discord_error(form, discord_enabled, discord_event_mask)
    if error is not None:
        return Err(error)

    return Ok(
        {
            'discord_enabled': discord_enabled,
            'discord_forum_channel_id': stripped_or_none(
                form.forum_channel_id.data
            ),
            'discord_forum_image_url': discord_forum_image_url,
            'discord_applied_tag_ids': parse_csv(form.applied_tag_ids.data),
            'discord_event_mask': discord_event_mask,
        }
    )


def _get_discord_error(
    form: Any, discord_enabled: bool, discord_event_mask: list[Any]
) -> str | None:
    if not discord_enabled:
        return None
    forum_channel_id = (form.forum_channel_id.data or '').strip()
    if not forum_channel_id:
        return gettext('Please enter a Discord forum channel ID.')
    if not discord_event_mask:
        return gettext('Please select at least one Discord forum event.')
    # Same checks as when Discord is configured after creation, so a
    # mistake shows up here and not after the tournament was created.
    if not is_discord_id(forum_channel_id):
        return gettext(
            'The Discord forum channel ID must consist of 17 to 20 digits.'
        )
    return validate_discord_applied_tag_ids(
        parse_csv(form.applied_tag_ids.data)
    )


def apply_to_created_tournament(
    party_id: PartyID, tournament_id: Any, state: dict[str, Any]
) -> None:
    """Configure Discord if enabled in the wizard; flash an error."""
    if not state.get('discord_enabled'):
        return

    discord_result = configure_discord(
        party_id,
        tournament_id,
        g.user.as_user(),
        DiscordConfiguration(
            enabled=True,
            forum_channel_id=state.get('discord_forum_channel_id'),
            discord_forum_image_url=state.get('discord_forum_image_url'),
            applied_tag_ids=state.get('discord_applied_tag_ids') or [],
            event_mask=state.get('discord_event_mask') or [],
            discord_dm_enabled=False,
            discord_dm_event_mask=[],
        ),
    )
    if discord_result.is_err():
        flash_error(discord_result.unwrap_err())


WIZARD_DETAILS_EXTENSION = WizardDetailsExtension(
    form_mixin=WizardDetailsDiscordFormMixin,
    prepare_form=prepare_form,
    parse_form=parse_form,
    apply_to_created_tournament=apply_to_created_tournament,
)
