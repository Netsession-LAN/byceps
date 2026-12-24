"""
byceps.services.tournament.qualifier_finals.blueprints.admin.form_settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The fields of this extension in the stage form: what they show, and
the settings read from them. Only a stage filled with qualifiers keeps
the settings; an unchecked field stores nothing.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask import request
from flask_babel import gettext, to_user_timezone, to_utc

from byceps.util.result import Err, Ok, Result

from byceps.services.tournament.qualifier_finals.settings import (
    AUTO_GENERATE,
    FILL_MISSING_WITH_BYES,
    get_starts_at,
    is_fed_by_qualifiers,
    QUALIFIER_SEEDING,
    SEEDING_BY_RANK,
    serialize_starts_at,
    SETTING_KEYS,
    STARTS_AT,
)


FIELD_PREFIX = 'qualifier_finals_'
_DATETIME_LOCAL_FORMAT = '%Y-%m-%dT%H:%M'


def parse_form_settings(
    form_data: Any, settings: dict[str, Any]
) -> Result[dict[str, Any], str]:
    settings = {
        key: value for key, value in settings.items() if key not in SETTING_KEYS
    }
    if not is_fed_by_qualifiers(settings):
        return Ok(settings)

    starts_at_result = _parse_starts_at(form_data.get(FIELD_PREFIX + STARTS_AT))
    if starts_at_result.is_err():
        return Err(starts_at_result.unwrap_err())

    settings.update(_read_choices(form_data))
    if (starts_at := starts_at_result.unwrap()) is not None:
        settings[STARTS_AT] = serialize_starts_at(starts_at)
    return Ok(settings)


def _read_choices(form_data: Any) -> dict[str, Any]:
    """Return the settings of the checked fields."""
    choices: dict[str, Any] = {
        key: True
        for key in (AUTO_GENERATE, FILL_MISSING_WITH_BYES)
        if form_data.get(FIELD_PREFIX + key)
    }
    if form_data.get(FIELD_PREFIX + QUALIFIER_SEEDING) == SEEDING_BY_RANK:
        choices[QUALIFIER_SEEDING] = SEEDING_BY_RANK
    return choices


def _parse_starts_at(raw_value: str | None) -> Result[datetime | None, str]:
    """Read the local time of the form as UTC."""
    raw_value = (raw_value or '').strip()
    if not raw_value:
        return Ok(None)

    try:
        local_value = datetime.strptime(raw_value, _DATETIME_LOCAL_FORMAT)
    except ValueError:
        return Err(gettext('Invalid start of the stage.'))

    return Ok(to_utc(local_value))


def get_form_values(stage: Any = None) -> dict[str, Any]:
    """Return the values of the fields: posted again after an error, else
    those of the stage (template global)."""
    if request.method == 'POST':
        return {
            key: request.form.get(FIELD_PREFIX + key, '')
            for key in SETTING_KEYS
        }

    settings = (stage.settings if stage is not None else None) or {}
    starts_at = get_starts_at(settings)
    return {
        AUTO_GENERATE: settings.get(AUTO_GENERATE, False),
        FILL_MISSING_WITH_BYES: settings.get(FILL_MISSING_WITH_BYES, False),
        QUALIFIER_SEEDING: settings.get(QUALIFIER_SEEDING, ''),
        STARTS_AT: (
            to_user_timezone(starts_at).strftime(_DATETIME_LOCAL_FORMAT)
            if starts_at is not None
            else ''
        ),
    }
