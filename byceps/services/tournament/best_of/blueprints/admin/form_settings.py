"""
byceps.services.tournament.best_of.blueprints.admin.form_settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The fields of this extension in the stage form: the number of games of
the stage, from the semi-finals and in the final. Only a duel stage
keeps the settings; an empty field stores nothing. Numbers for single
rounds, which the form does not show, are kept.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import request
from flask_babel import gettext

from byceps.database import db
from byceps.util.result import Err, Ok, Result

from byceps.services.tournament.best_of.settings import (
    BEST_OF,
    BEST_OF_BY_ROUND,
    DUEL_STAGE_TYPES,
    GAME_COUNTS,
    KNOCKOUT_STAGE_TYPES,
    get_game_counts_by_round,
    SETTING_KEYS,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import StageType

from .form_fields import ROUND_FIELDS, STAGE_FIELD


def parse_form_settings(
    form_data: Any, settings: dict[str, Any]
) -> Result[dict[str, Any], str]:
    """Return the settings with the numbers of games (stage form
    settings parser)."""
    settings = {
        key: value for key, value in settings.items() if key not in SETTING_KEYS
    }
    stage_type = _get_stage_type(form_data)
    if stage_type not in DUEL_STAGE_TYPES:
        return Ok(settings)

    old_settings = _get_old_settings()
    read_result = _read_game_counts(
        form_data, old_settings, stage_type in KNOCKOUT_STAGE_TYPES
    )
    if read_result.is_err():
        return Err(read_result.unwrap_err())

    settings.update(read_result.unwrap())
    return Ok(settings)


def _read_game_counts(
    form_data: Any, old_settings: dict[str, Any], is_knockout: bool
) -> Result[dict[str, Any], str]:
    """Return the settings of the filled fields, with the numbers for
    single rounds kept from before. Only a knockout stage has fields for
    the semi-finals and the final."""
    fields = [(BEST_OF, STAGE_FIELD)]
    if is_knockout:
        fields.extend(ROUND_FIELDS.items())

    values = {}
    for key, field_name in fields:
        value_result = _read_game_count(form_data.get(field_name))
        if value_result.is_err():
            return Err(value_result.unwrap_err())
        if (value := value_result.unwrap()) is not None:
            values[key] = value

    return Ok(_move_round_values(values, old_settings))


def _move_round_values(
    values: dict[str, Any], old_settings: dict[str, Any]
) -> dict[str, Any]:
    """Put the numbers of the semi-finals and the final with those of
    single rounds kept from before."""
    by_round = {
        key: value
        for key, value in get_game_counts_by_round(old_settings).items()
        if key not in ROUND_FIELDS
    }
    for key in ROUND_FIELDS:
        if key in values:
            by_round[key] = values.pop(key)
    if by_round:
        values[BEST_OF_BY_ROUND] = by_round
    return values


def _read_game_count(raw_value: str | None) -> Result[int | None, str]:
    raw_value = (raw_value or '').strip()
    if not raw_value:
        return Ok(None)
    if raw_value not in {str(count) for count in GAME_COUNTS}:
        return Err(gettext('Please choose a valid number of games.'))
    return Ok(int(raw_value))


def _get_stage_type(form_data: Any) -> StageType | None:
    try:
        return StageType(form_data.get('type'))
    except ValueError:
        return None


def _get_stage_id() -> Any:
    """Return the ID of the stage the form changes, if any."""
    return (request.view_args or {}).get('stage_id')


def _get_old_settings() -> dict[str, Any]:
    stage_id = _get_stage_id()
    if stage_id is None:
        return {}

    db_stage = db.session.get(DbTournamentStage, stage_id)
    return dict(db_stage.settings_json or {}) if db_stage is not None else {}
