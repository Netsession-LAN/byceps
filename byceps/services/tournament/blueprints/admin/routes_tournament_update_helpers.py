"""
byceps.services.tournament.blueprints.admin.routes_tournament_update_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Steps of the tournament update form and its submission (see
`routes_tournament_update`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from flask import g, request
from flask_babel import gettext, to_utc

from byceps.services.party.models import PartyID
from byceps.services.tournament import (
    tournament_admin_service,
    tournament_service,
)
from byceps.services.tournament.blueprints.admin.routes_tournament_form_checks import (
    get_sponsor_logo_error,
    is_invalid_tournament_logo_url,
    stripped_or_none,
)
from byceps.services.tournament.blueprints.admin.wizard_forms import (
    set_logo_choices_for_form,
    set_rules_template_choices_for_form,
)
from byceps.services.tournament.blueprints.admin.wizard_helpers import (
    get_available_tournament_admin_users,
    parse_admin_user_ids,
    parse_category_id,
    set_category_choices_for_form,
)
from byceps.services.tournament.forms import TournamentForm
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)
from byceps.services.user.models import UserID
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.result import Err, Ok, Result


@dataclass(frozen=True, kw_only=True)
class UpdateSelection:
    tournament_logo_url: str | None
    is_sponsored: bool
    sponsor_logo_url: str | None
    category_id: UUID


@dataclass(frozen=True, kw_only=True)
class UpdateFollowUp:
    """What to do once the tournament data has been stored."""

    admin_user_ids: set[UserID]
    mode_changed: bool
    registration_mode_changed: bool


def build_update_follow_up(
    form: TournamentForm, tournament: Any, available_admin_user_ids: set[str]
) -> UpdateFollowUp:
    """Return the selected admins and which modes the form changes."""
    return UpdateFollowUp(
        admin_user_ids=parse_admin_user_ids(
            form.admin_user_ids.data, available_admin_user_ids
        ),
        mode_changed=form.mode.data != tournament.mode.value,
        registration_mode_changed=(
            form.registration_mode.data != tournament.registration_mode.value
        ),
    )


def set_update_form_choices(
    form: Any, party_id: PartyID, tournament: Any, available_admin_users: Any
) -> None:
    """Set the admin, logo and rules template choices of the form."""
    form.set_admin_user_choices(
        [(str(user.id), user.screen_name) for user in available_admin_users]
    )
    set_logo_choices_for_form(
        form,
        selected_tournament_logo_url=tournament.logo_url,
        selected_sponsor_logo_url=tournament.sponsor_logo_url,
    )
    set_rules_template_choices_for_form(
        form,
        party_id,
        selected_slug=tournament.rules_page_slug,
    )


def build_submitted_update_form(
    party_id: PartyID, tournament: Any
) -> tuple[TournamentForm, set[str]]:
    """Build the submitted form and the IDs of the available admins."""
    form = TournamentForm(request.form)
    set_category_choices_for_form(form, party_id)
    available_admin_users = get_available_tournament_admin_users()
    available_admin_user_ids = {str(user.id) for user in available_admin_users}
    set_update_form_choices(form, party_id, tournament, available_admin_users)
    return form, available_admin_user_ids


def parse_update_selection(form: TournamentForm) -> UpdateSelection | None:
    """Check logos and category; flash the error and return `None`."""
    tournament_logo_url = stripped_or_none(form.tournament_logo_url.data)
    if is_invalid_tournament_logo_url(tournament_logo_url):
        flash_error(gettext('Invalid tournament logo selected.'))
        return None

    is_sponsored = bool(form.is_sponsored.data)
    sponsor_logo_url = stripped_or_none(form.sponsor_logo_url.data)
    sponsor_logo_error = get_sponsor_logo_error(is_sponsored, sponsor_logo_url)
    if sponsor_logo_error is not None:
        flash_error(sponsor_logo_error)
        return None

    category_id = parse_category_id(form.category_id.data)
    if category_id is None:
        flash_error(gettext('Please select a valid category.'))
        return None

    return UpdateSelection(
        tournament_logo_url=tournament_logo_url,
        is_sponsored=is_sponsored,
        sponsor_logo_url=sponsor_logo_url,
        category_id=category_id,
    )


def _utc_or_empty(value: datetime | None) -> datetime | None:
    return value and to_utc(value)


def _is_solo(form: TournamentForm) -> bool:
    return form.registration_mode.data == RegistrationMode.solo.value


def _team_size(form: TournamentForm) -> Any:
    return 1 if _is_solo(form) else form.team_size.data


def _substitute_count(form: TournamentForm) -> Any:
    return 0 if _is_solo(form) else form.substitute_count.data


def _coin_charge_mode(form: TournamentForm) -> CoinChargeMode:
    return CoinChargeMode(
        CoinChargeMode.all_members.value
        if _is_solo(form)
        else form.coin_charge_mode.data
    )


def update_tournament_from_form(
    party_id: PartyID,
    tournament_id: Any,
    form: TournamentForm,
    selection: UpdateSelection,
) -> Result:
    """Store the submitted tournament data."""
    values = TournamentFieldValues(
        mode=TournamentMode(form.mode.data),
        registration_mode=RegistrationMode(form.registration_mode.data),
        title=form.title.data,
        subtitle=form.subtitle.data,
        logo_url=selection.tournament_logo_url,
        is_sponsored=selection.is_sponsored,
        sponsor_logo_url=selection.sponsor_logo_url,
        game=form.game.data,
        starts_at=_utc_or_empty(form.starts_at.data),
        visible_on_site=bool(form.visible_on_site.data),
        rules_page_slug=form.rules_template_slug.data,
        registration_open=bool(form.registration_open.data),
        registration_deadline=_utc_or_empty(form.registration_deadline.data),
        roster_lock_at=_utc_or_empty(form.roster_lock_at.data),
        checkin_open_at=_utc_or_empty(form.checkin_open_at.data),
        checkin_close_at=_utc_or_empty(form.checkin_close_at.data),
        team_size=_team_size(form),
        substitute_count=_substitute_count(form),
        participant_limit=form.participant_limit.data,
        coin_cost=form.coin_cost.data,
        coin_refund_policy=CoinRefundPolicy(form.coin_refund_policy.data),
        coin_charge_mode=_coin_charge_mode(form),
    )
    return tournament_service.update_tournament(
        party_id,
        tournament_id,
        g.user.as_user(),
        values,
        category_id=selection.category_id,
    )


def _finish_tournament_update(
    party_id: PartyID, tournament_id: Any, follow_up: UpdateFollowUp
) -> None:
    """Store the admins and flash the success messages."""
    set_admin_result = tournament_admin_service.set_tournament_admin_user_ids(
        party_id,
        tournament_id,
        follow_up.admin_user_ids,
        g.user.as_user(),
    )
    if set_admin_result.is_err():
        flash_error(set_admin_result.unwrap_err())

    flash_success(gettext('Tournament has been saved.'))
    if follow_up.mode_changed:
        flash_success(gettext('Mode changed, old stages have been deleted.'))
    if follow_up.registration_mode_changed:
        flash_success(gettext('Registration mode has been changed.'))


def handle_update_result(
    result: Result,
    party_id: PartyID,
    tournament_id: Any,
    follow_up: UpdateFollowUp,
) -> bool:
    """Finish a successful update; flash the error and return false."""
    match result:
        case Ok(_):
            _finish_tournament_update(party_id, tournament_id, follow_up)
        case Err(message):
            flash_error(message)
            return False

    return True
