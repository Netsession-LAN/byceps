"""
byceps.services.tournament.qualifier_finals.settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The settings of a stage filled with qualifiers that this extension
reads. None of them is set by default; then the stage is drawn by hand,
in the order of its source stages, and refused if a source stage has
too few ranked participants – as without this extension.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any


# Draw the stage as soon as all of its source stages are completed.
AUTO_GENERATE = 'auto_generate'
# Take what a source stage has if it has fewer than the top count.
FILL_MISSING_WITH_BYES = 'fill_missing_with_byes'
# `by_rank`: all winners first, then all runners-up, and so on.
QUALIFIER_SEEDING = 'qualifier_seeding'
SEEDING_BY_RANK = 'by_rank'
# When the first round starts at the earliest (UTC, ISO 8601).
STARTS_AT = 'starts_at'

SETTING_KEYS = (
    AUTO_GENERATE,
    FILL_MISSING_WITH_BYES,
    QUALIFIER_SEEDING,
    STARTS_AT,
)


def is_fed_by_qualifiers(settings: dict[str, Any] | None) -> bool:
    return (settings or {}).get('participant_source_mode') == 'stage_qualifiers'


def generates_automatically(settings: dict[str, Any] | None) -> bool:
    return is_fed_by_qualifiers(settings) and bool(settings.get(AUTO_GENERATE))


def fills_missing_with_byes(settings: dict[str, Any] | None) -> bool:
    return is_fed_by_qualifiers(settings) and bool(
        settings.get(FILL_MISSING_WITH_BYES)
    )


def seeds_by_rank(settings: dict[str, Any] | None) -> bool:
    return (
        is_fed_by_qualifiers(settings)
        and settings.get(QUALIFIER_SEEDING) == SEEDING_BY_RANK
    )


def get_starts_at(settings: dict[str, Any] | None) -> datetime | None:
    """Return the start of the stage (UTC), if set and valid."""
    raw_value = (settings or {}).get(STARTS_AT)
    if not raw_value or not is_fed_by_qualifiers(settings):
        return None

    try:
        return datetime.fromisoformat(raw_value)
    except TypeError, ValueError:
        return None


def serialize_starts_at(value: datetime) -> str:
    return value.replace(second=0, microsecond=0).isoformat()
