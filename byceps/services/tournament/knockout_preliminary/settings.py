"""
byceps.services.tournament.knockout_preliminary.settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The stage setting of a knockout preliminary round.

`play_until_remaining` marks a single elimination stage as knockout
preliminary round. Empty (`None`) means it is played out; a number
(a power of two) means it stops as soon as that many participants are
left.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import gettext

from byceps.services.tournament.models import StageType
from byceps.util.result import Err, Ok, Result


PLAY_UNTIL_REMAINING_KEY = 'play_until_remaining'


def is_knockout_preliminary(stage_type: StageType | str, settings) -> bool:
    """A single elimination stage with the setting of its own."""
    type_value = getattr(stage_type, 'value', stage_type)
    return (
        type_value == StageType.single_elimination.value
        and PLAY_UNTIL_REMAINING_KEY in (settings or {})
    )


def parse_play_until_remaining(
    settings: dict[str, Any] | None,
) -> Result[int | None, str]:
    """Return how many participants are left when the stage stops, or
    `None` if it is played out."""
    raw_value = (settings or {}).get(PLAY_UNTIL_REMAINING_KEY)
    if raw_value in (None, ''):
        return Ok(None)

    try:
        value = int(raw_value)
    except TypeError, ValueError:
        return Err(_get_invalid_error())

    if value < 2 or value & (value - 1):
        return Err(_get_invalid_error())

    return Ok(value)


def _get_invalid_error() -> str:
    return gettext(
        'The number of participants left when the preliminary round stops '
        'must be a power of two of at least 2.'
    )
