"""
byceps.services.tournament.notifications.blueprints.admin.routes_party
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Party-wide settings of the notifications (browser push, Discord DMs).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g, request
from flask_babel import gettext

from byceps.services.tournament import tournament_service
from byceps.services.tournament.blueprints.admin.result_helpers import (
    get_party_or_404,
)
from byceps.services.tournament.notifications import (
    browser_push_service,
    discord_dm_outbox,
    discord_dm_service,
)
from byceps.services.tournament.notifications.forms import (
    BrowserPushConfigForm,
    DiscordDmConfigForm,
)
from byceps.services.tournament.notifications.models import (
    DiscordDmConfigUpdate,
)
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required, redirect_to

from .event_choices import DISCORD_DM_EVENT_CHOICES


_NOTIFICATIONS_INDEX = '.notifications_index'


def _build_browser_push_form(party_id, erroneous_form):
    if isinstance(erroneous_form, BrowserPushConfigForm):
        return erroneous_form

    form = BrowserPushConfigForm()
    config = browser_push_service.get_browser_push_config(party_id)
    form.enabled.data = config.enabled
    return form


def _build_discord_dm_form(party_id, erroneous_form):
    if isinstance(erroneous_form, DiscordDmConfigForm):
        return erroneous_form

    form = _create_discord_dm_form()
    config = discord_dm_service.get_discord_dm_config(party_id)
    form.enabled.data = config.enabled
    form.application_id.data = config.application_id
    form.default_event_mask.data = config.default_event_mask
    return form


def _create_discord_dm_form(formdata=None) -> DiscordDmConfigForm:
    form = DiscordDmConfigForm(formdata)
    form.default_event_mask.choices = DISCORD_DM_EVENT_CHOICES
    return form


def _count_subscribed_participants(party_id, tournaments):
    return {
        tournament.id: browser_push_service.count_browser_push_subscribed_participants_for_tournament(
            party_id, tournament.id
        )
        for tournament in tournaments
    }


@permission_required('tournament.view')
@templated('admin/tournament/notifications/index')
def notifications_index(party_id, erroneous_form=None):
    party = get_party_or_404(party_id)
    tournaments = tournament_service.get_tournaments_for_party(party.id)

    return {
        'party': party,
        'browser_push_config': browser_push_service.get_browser_push_config(
            party.id
        ),
        'browser_push_form': _build_browser_push_form(party.id, erroneous_form),
        'discord_dm_config': discord_dm_service.get_discord_dm_config(party.id),
        'discord_dm_form': _build_discord_dm_form(party.id, erroneous_form),
        'discord_dm_bot_token_masked': discord_dm_service.get_masked_discord_dm_bot_token(
            party.id
        ),
        'tournaments': tournaments,
        'subscribed_counts_by_tournament_id': (
            _count_subscribed_participants(party.id, tournaments)
        ),
    }


@permission_required('tournament.manage')
def notifications_update(party_id):
    party = get_party_or_404(party_id)
    form = BrowserPushConfigForm(request.form)
    if not form.validate():
        flash_error(
            gettext('Browser notification settings could not be saved.')
        )
        return notifications_index(party.id, form)

    match browser_push_service.configure_browser_push(
        party.id,
        enabled=bool(form.enabled.data),
    ):
        case Err(message):
            flash_error(gettext(message))
        case Ok(_config):
            flash_success(
                gettext('Browser notification settings have been saved.')
            )

    return redirect_to(_NOTIFICATIONS_INDEX, party_id=party.id)


@permission_required('tournament.manage')
def notifications_discord_dm_update(party_id):
    party = get_party_or_404(party_id)
    form = _create_discord_dm_form(request.form)
    if not form.validate():
        flash_error(
            gettext('Discord direct message settings could not be saved.')
        )
        return notifications_index(party.id, form)

    match discord_dm_service.configure_discord_dm(
        party.id,
        DiscordDmConfigUpdate(
            enabled=bool(form.enabled.data),
            application_id=form.application_id.data,
            bot_token=form.bot_token.data,
            default_event_mask=form.default_event_mask.data or [],
        ),
    ):
        case Err(message):
            flash_error(gettext(message))
        case Ok(_config):
            flash_success(
                gettext('Discord direct message settings have been saved.')
            )

    return redirect_to(_NOTIFICATIONS_INDEX, party_id=party.id)


@permission_required('tournament.manage')
def notifications_discord_dm_send_test(party_id):
    party = get_party_or_404(party_id)

    match discord_dm_outbox.send_test_discord_dm(party.id, g.user.id):
        case Err(message):
            flash_error(gettext(message))
        case Ok(_):
            flash_success(gettext('Discord test message has been sent.'))

    return redirect_to(_NOTIFICATIONS_INDEX, party_id=party.id)


def register_party_routes(blueprint) -> None:
    blueprint.add_url_rule(
        '/for_party/<party_id>/notifications',
        view_func=notifications_index,
        methods=['GET'],
    )
    blueprint.add_url_rule(
        '/for_party/<party_id>/notifications',
        view_func=notifications_update,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        '/for_party/<party_id>/notifications/discord-dm',
        view_func=notifications_discord_dm_update,
        methods=['POST'],
    )
    blueprint.add_url_rule(
        '/for_party/<party_id>/notifications/discord-dm/test',
        view_func=notifications_discord_dm_send_test,
        methods=['POST'],
    )
