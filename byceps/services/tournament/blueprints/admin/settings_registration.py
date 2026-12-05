"""
byceps.services.tournament.blueprints.admin.settings_registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Settings sections "Registration" (single players or teams, team size,
places, deadline) and "Check-in" (whether it is used, and when).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from byceps.services.tournament.forms.tournament_settings import (
    CheckinSettingsForm,
    RegistrationSettingsForm,
)
from byceps.services.tournament.models import RegistrationMode
from byceps.util.result import Ok, Result

from .settings_section import (
    local_or_none,
    SectionChanges,
    SettingsSection,
    utc_or_none,
)


def _registration_form_data(
    tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    return {
        'registration_mode': tournament.registration_mode.value,
        'team_size': tournament.team_size or 1,
        'participant_limit': tournament.participant_limit,
        'registration_deadline': local_or_none(
            tournament.registration_deadline
        ),
    }


def _parse_registration(
    form: Any, tournament: Any
) -> Result[SectionChanges, str]:
    registration_mode = RegistrationMode(form.registration_mode.data)
    messages = []
    if registration_mode != tournament.registration_mode:
        messages.append(gettext('Registration mode has been changed.'))

    return Ok(
        SectionChanges(
            values={
                'registration_mode': registration_mode,
                'team_size': form.team_size.data,
                'participant_limit': form.participant_limit.data,
                'registration_deadline': utc_or_none(
                    form.registration_deadline.data
                ),
            },
            messages=messages,
        )
    )


REGISTRATION_SECTION = SettingsSection(
    name='registration',
    label=lambda: gettext('Registration'),
    form_class=RegistrationSettingsForm,
    form_data=_registration_form_data,
    prepare=lambda form, party_id, tournament: None,
    parse=_parse_registration,
)


def _checkin_form_data(
    tournament: Any, context: dict[str, Any]
) -> dict[str, Any]:
    open_at = local_or_none(tournament.checkin_open_at)
    close_at = local_or_none(tournament.checkin_close_at)
    return {
        'use_checkin': open_at is not None or close_at is not None,
        'checkin_open_at': open_at,
        'checkin_close_at': close_at,
    }


def _parse_checkin(form: Any, tournament: Any) -> Result[SectionChanges, str]:
    """Without check-in, both times are empty."""
    use_checkin = bool(form.use_checkin.data)
    return Ok(
        SectionChanges(
            values={
                'checkin_open_at': utc_or_none(form.checkin_open_at.data)
                if use_checkin
                else None,
                'checkin_close_at': utc_or_none(form.checkin_close_at.data)
                if use_checkin
                else None,
            }
        )
    )


CHECKIN_SECTION = SettingsSection(
    name='checkin',
    label=lambda: gettext('Check-in'),
    form_class=CheckinSettingsForm,
    form_data=_checkin_form_data,
    prepare=lambda form, party_id, tournament: None,
    parse=_parse_checkin,
)
