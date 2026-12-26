"""
byceps.services.tournament.blueprints.admin.settings_advanced
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Settings sections "Coins" (offered only if coins are used for the
party) and "Advanced" (mode, substitutes, roster lock, sponsor, admins,
visibility and registration).

Fields that only teams have are left out for single players; their
stored values stay as they are.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from byceps.services.tournament.coin_service_settings import get_coin_settings
from byceps.services.tournament.forms.tournament_settings import (
    AdvancedSettingsForm,
    CoinsSettingsForm,
)
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    TournamentMode,
)
from byceps.util.result import Err, Ok, Result

from .routes_tournament_form_checks import (
    get_sponsor_logo_error,
    stripped_or_none,
)
from .settings_section import (
    is_solo,
    local_or_none,
    SectionChanges,
    SettingsSection,
    utc_or_none,
)
from .tournament_form_helpers import (
    get_available_tournament_admin_users,
    parse_admin_user_ids,
    set_sponsor_logo_choices_for_form,
)


_TEAM_ONLY_ADVANCED_FIELDS = ('substitute_count', 'roster_lock_at')


def _coins_form_data(tournament: Any, context: dict[str, Any]) -> dict:
    return {
        'coin_cost': tournament.coin_cost,
        'coin_refund_policy': tournament.coin_refund_policy.value,
        'coin_charge_mode': tournament.coin_charge_mode.value,
    }


def _prepare_coins(form: Any, party_id: Any, tournament: Any) -> None:
    if is_solo(tournament):
        del form.coin_charge_mode


def _parse_coins(form: Any, tournament: Any) -> Result[SectionChanges, str]:
    charge_mode = (
        CoinChargeMode(form.coin_charge_mode.data)
        if 'coin_charge_mode' in form
        else tournament.coin_charge_mode
    )
    return Ok(
        SectionChanges(
            values={
                'coin_cost': form.coin_cost.data,
                'coin_refund_policy': CoinRefundPolicy(
                    form.coin_refund_policy.data
                ),
                'coin_charge_mode': charge_mode,
            }
        )
    )


COINS_SECTION = SettingsSection(
    name='coins',
    label=lambda: gettext('Coins'),
    form_class=CoinsSettingsForm,
    form_data=_coins_form_data,
    prepare=_prepare_coins,
    parse=_parse_coins,
    is_offered=lambda party_id: get_coin_settings(party_id).enabled,
)


def _advanced_form_data(tournament: Any, context: dict[str, Any]) -> dict:
    return {
        'mode': tournament.mode.value,
        'substitute_count': tournament.substitute_count or 0,
        'roster_lock_at': local_or_none(tournament.roster_lock_at),
        'is_sponsored': tournament.is_sponsored,
        'sponsor_logo_url': tournament.sponsor_logo_url,
        'admin_user_ids': [
            str(user_id)
            for user_id in sorted(context['admin_user_ids'], key=str)
        ],
        'visible_on_site': tournament.visible_on_site,
        'registration_open': tournament.registration_open,
    }


def _prepare_advanced(form: Any, party_id: Any, tournament: Any) -> None:
    set_sponsor_logo_choices_for_form(
        form, selected_url=tournament.sponsor_logo_url
    )
    form.set_admin_user_choices(
        [
            (str(user.id), user.screen_name)
            for user in get_available_tournament_admin_users()
        ]
    )
    if is_solo(tournament):
        for name in _TEAM_ONLY_ADVANCED_FIELDS:
            del form[name]


def _team_values(form: Any) -> dict[str, Any]:
    if 'substitute_count' not in form:
        return {}

    return {
        'substitute_count': form.substitute_count.data,
        'roster_lock_at': utc_or_none(form.roster_lock_at.data),
    }


def _parse_advanced(form: Any, tournament: Any) -> Result[SectionChanges, str]:
    is_sponsored = bool(form.is_sponsored.data)
    sponsor_logo_url = stripped_or_none(form.sponsor_logo_url.data)
    error = get_sponsor_logo_error(is_sponsored, sponsor_logo_url)
    if error is not None:
        return Err(error)

    mode = TournamentMode(form.mode.data)
    messages = []
    if mode != tournament.mode:
        messages.append(gettext('Mode changed, old stages have been deleted.'))

    available_ids = {
        str(user.id) for user in get_available_tournament_admin_users()
    }
    return Ok(
        SectionChanges(
            values={
                'mode': mode,
                'is_sponsored': is_sponsored,
                'sponsor_logo_url': sponsor_logo_url,
                'visible_on_site': bool(form.visible_on_site.data),
                'registration_open': bool(form.registration_open.data),
                **_team_values(form),
            },
            admin_user_ids=parse_admin_user_ids(
                form.admin_user_ids.data, available_ids
            ),
            messages=messages,
        )
    )


ADVANCED_SECTION = SettingsSection(
    name='advanced',
    label=lambda: gettext('Advanced'),
    form_class=AdvancedSettingsForm,
    form_data=_advanced_form_data,
    prepare=_prepare_advanced,
    parse=_parse_advanced,
)
