"""
byceps.services.tournament.blueprints.admin.settings_sections
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The sections of the settings tab of a tournament, their forms on the
page, and saving one of them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from flask import g

from byceps.services.tournament import (
    tournament_admin_service,
    tournament_service,
)
from byceps.services.tournament.tournament_situation import (
    check_action,
    TournamentAction,
)
from byceps.services.tournament.tourney_tournament_fields import (
    field_values_from_tournament,
)
from byceps.util.framework.flash import flash_error
from byceps.util.result import Err, Ok, Result

from .settings_advanced import ADVANCED_SECTION, COINS_SECTION
from .settings_general import GENERAL_SECTION
from .settings_registration import CHECKIN_SECTION, REGISTRATION_SECTION
from .settings_section import SectionChanges, SettingsSection, stored_times


SECTIONS: tuple[SettingsSection, ...] = (
    GENERAL_SECTION,
    REGISTRATION_SECTION,
    CHECKIN_SECTION,
    COINS_SECTION,
    ADVANCED_SECTION,
)

_SECTIONS_BY_NAME = {section.name: section for section in SECTIONS}


@dataclass(frozen=True, kw_only=True)
class SettingsTab:
    """What the settings tab shows: forms to save, or the values only."""

    editable: bool
    refusal: str | None
    sections: list[tuple[SettingsSection, Any]]


def find_offered_section(name: str, party_id: Any) -> SettingsSection | None:
    section = _SECTIONS_BY_NAME.get(name)
    if section is None or not section.is_offered(party_id):
        return None

    return section


def build_form(
    section: SettingsSection, party_id: Any, tournament: Any, **kwargs: Any
) -> Any:
    """Return the section's form, with `formdata` or the stored values."""
    form = section.form_class(**kwargs)
    form.stored_times = stored_times(tournament)
    section.prepare(form, party_id, tournament)
    return form


def build_settings_tab(
    party_id: Any,
    tournament: Any,
    erroneous_forms: dict[str, Any] | None = None,
) -> SettingsTab:
    """Return the forms of the offered sections; a form that was sent
    with errors is shown as it was sent."""
    situation_check = check_action(
        tournament.status, TournamentAction.change_settings
    )
    editable = g.user.has_permission('tournament.manage') and (
        situation_check.is_ok()
    )
    context = {
        'admin_user_ids': tournament_admin_service.get_tournament_admin_user_ids(
            tournament.id
        )
    }
    erroneous_forms = erroneous_forms or {}
    sections = []
    for section in SECTIONS:
        if not section.is_offered(party_id):
            continue
        form = erroneous_forms.get(section.name) or build_form(
            section,
            party_id,
            tournament,
            data=section.form_data(tournament, context),
        )
        sections.append((section, form))

    return SettingsTab(
        editable=editable,
        refusal=None
        if situation_check.is_ok()
        else situation_check.unwrap_err(),
        sections=sections,
    )


def save_section(
    section: SettingsSection, form: Any, party_id: Any, tournament: Any
) -> Result[SectionChanges, str]:
    """Store the section's changes on top of the stored values."""
    parse_result = section.parse(form, tournament)
    if parse_result.is_err():
        return parse_result
    changes = parse_result.unwrap()

    initiator = g.user.as_user()
    values = replace(field_values_from_tournament(tournament), **changes.values)
    update_result = tournament_service.update_tournament(
        party_id,
        tournament.id,
        initiator,
        values,
        category_id=changes.category_id,
    )
    if update_result.is_err():
        return Err(update_result.unwrap_err())

    if changes.admin_user_ids is not None:
        admins_result = tournament_admin_service.set_tournament_admin_user_ids(
            party_id, tournament.id, changes.admin_user_ids, initiator
        )
        if admins_result.is_err():
            flash_error(admins_result.unwrap_err())

    return Ok(changes)
