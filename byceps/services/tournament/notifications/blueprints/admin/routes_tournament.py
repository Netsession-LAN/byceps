"""
byceps.services.tournament.notifications.blueprints.admin.routes_tournament
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Routes to send a notification to the participants of a tournament and
to configure its Discord integration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import g, request
from flask_babel import gettext

from byceps.services.party.models import PartyID
from byceps.services.tournament.blueprints.admin.result_helpers import (
    _get_tournament_or_404,
    get_party_or_404,
    parse_csv,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_form_checks import (
    stripped_or_none,
)
from byceps.services.tournament.notifications import notification_service
from byceps.services.tournament.notifications.discord_service import (
    configure_discord,
)
from byceps.services.tournament.notifications.models import (
    DiscordConfiguration,
)
from byceps.services.tournament.notifications.forms import (
    DiscordConfigForm,
    TournamentNotificationSendForm,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required, redirect_to

from .discord_form import (
    build_discord_config_form,
    is_invalid_discord_forum_image_url,
)


def _redirect_to_tab(party_id: PartyID, tournament_id: Any, tab: str):
    return redirect_to(
        '.view', party_id=party_id, tournament_id=tournament_id, tab=tab
    )


def _send_notification(
    party_id: PartyID, tournament_id: Any, form: TournamentNotificationSendForm
) -> None:
    match notification_service.send_manual_tournament_notification(
        party_id,
        tournament_id,
        g.user.as_user(),
        notification_service.ManualNotification(
            title=form.title.data or '',
            body=form.body.data or '',
            target_url=form.target_url.data or None,
        ),
    ):
        case Err(message):
            flash_error(gettext(message))
        case Ok(dispatch_result):
            for message in _describe_dispatch(dispatch_result):
                flash_success(message)


def _describe_dispatch(
    dispatch_result: notification_service.ManualNotificationDispatchResult,
) -> list[str]:
    """Return a message for each channel the notification was sent
    through."""
    messages = []
    if dispatch_result.channels.browser_push:
        messages.append(
            gettext(
                'Notification has been sent to %(user_count)s participants with %(subscription_count)s active browser subscriptions.',
                user_count=dispatch_result.recipient_user_count,
                subscription_count=dispatch_result.subscription_count,
            )
        )
    if dispatch_result.channels.discord_forum:
        messages.append(
            gettext(
                'Notification has been queued for the Discord forum thread.'
            )
        )
    return messages


def _parse_discord_update_values(form: DiscordConfigForm) -> dict[str, Any]:
    return {
        'tag_ids': parse_csv(form.applied_tag_ids.data),
        'event_mask': list(form.event_mask.data or []),
        'discord_dm_event_mask': list(form.discord_dm_event_mask.data or []),
        'discord_forum_image_url': stripped_or_none(
            form.discord_forum_image_url.data
        ),
    }


def _apply_discord_update(
    party_id: PartyID,
    tournament_id: Any,
    form: DiscordConfigForm,
    values: dict[str, Any],
) -> None:
    match configure_discord(
        party_id,
        tournament_id,
        g.user.as_user(),
        DiscordConfiguration(
            enabled=bool(form.discord_enabled.data),
            forum_channel_id=form.forum_channel_id.data,
            discord_forum_image_url=values['discord_forum_image_url'],
            applied_tag_ids=values['tag_ids'],
            event_mask=values['event_mask'],
            discord_dm_enabled=bool(form.discord_dm_enabled.data),
            discord_dm_event_mask=values['discord_dm_event_mask'],
        ),
    ):
        case Ok(_):
            flash_success(gettext('Discord configuration has been updated.'))
        case Err(message):
            flash_error(message)


def register_tournament_routes(blueprint) -> None:
    @blueprint.post(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/notifications/send'
    )
    @permission_required('tournament.manage')
    def tournament_notification_send(party_id, tournament_id):
        party = get_party_or_404(party_id)
        tournament = _get_tournament_or_404(party.id, tournament_id)
        form = TournamentNotificationSendForm(request.form)
        if not form.validate():
            flash_error(gettext('Notification could not be sent.'))
        else:
            _send_notification(party.id, tournament.id, form)

        return _redirect_to_tab(party.id, tournament.id, 'notifications')

    @blueprint.post(
        '/for_party/<party_id>/tournaments/<uuid:tournament_id>/discord'
    )
    @permission_required('tournament.manage')
    def discord_update(party_id, tournament_id):
        party = get_party_or_404(party_id)
        tournament = _get_tournament_or_404(party.id, tournament_id)

        form = build_discord_config_form(request.form)
        if not form.validate():
            flash_error(gettext('Discord configuration is invalid.'))
            return _redirect_to_tab(party.id, tournament.id, 'discord')

        values = _parse_discord_update_values(form)
        if is_invalid_discord_forum_image_url(
            values['discord_forum_image_url']
        ):
            flash_error(gettext('The selected Discord forum image is invalid.'))
            return _redirect_to_tab(party.id, tournament.id, 'discord')

        _apply_discord_update(party.id, tournament.id, form, values)

        return _redirect_to_tab(party.id, tournament.id, 'discord')
