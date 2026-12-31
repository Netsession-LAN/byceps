"""
byceps.services.tournament.stage_sources
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The stages a stage takes its participants from, as its settings name
them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from .models import StageID


def get_source_stage_ids(settings: Mapping[str, Any]) -> list[StageID]:
    """Return the stages the stage takes its participants from."""
    if settings.get('participant_source_mode', 'tournament') == 'tournament':
        return []

    raw_ids = settings.get('qualifier_source_stage_ids')
    if not isinstance(raw_ids, list):
        return []

    stage_ids = []
    for raw_id in raw_ids:
        try:
            stage_ids.append(StageID(UUID(str(raw_id))))
        except ValueError:
            continue
    return stage_ids


def has_source_link_changed(
    existing_settings: Mapping[str, Any],
    new_settings: Mapping[str, Any],
    *,
    type_changed: bool,
) -> bool:
    """Return whether the change creates a new pair of types."""
    if type_changed:
        return True

    if 'participant_source_mode' not in new_settings:
        return False

    return get_source_stage_ids(existing_settings) != get_source_stage_ids(
        new_settings
    )
