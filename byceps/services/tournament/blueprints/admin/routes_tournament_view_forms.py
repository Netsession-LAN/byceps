"""
byceps.services.tournament.blueprints.admin.routes_tournament_view_forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage selection and stage builder data of the tournament detail page (see `routes_tournament_view`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask import request

from byceps.services.party.models import PartyID
from byceps.services.tournament.blueprints.admin.stage_builder_flatout2_generation import (
    build_stage_generation_state,
)
from byceps.services.tournament.blueprints.admin.stage_builder_stage_meta import (
    build_stage_builder_container_preview_meta,
    build_stage_builder_meta,
)


def _parse_stage_uuid(value: str) -> UUID | None:
    try:
        return UUID(value)
    except ValueError:
        return None


def _get_default_stage(stage_tabs: list[Any], stages: list[Any]) -> Any:
    if stage_tabs:
        return stage_tabs[0]
    return stages[0] if stages else None


def _find_stage(stages: list[Any], stage_id: UUID, default: Any) -> Any:
    return next(
        (stage for stage in stages if stage.id == stage_id),
        default,
    )


def select_stage(
    stages: list[Any],
    stage_tabs: list[Any],
    *,
    default: Any = None,
    requested_stage_id: Any = None,
) -> Any:
    """Return the requested stage (by default the one of the `stage_id`
    argument), else the default one."""
    requested_stage_id = str(
        requested_stage_id or request.args.get('stage_id') or ''
    )
    selected_stage = default or _get_default_stage(stage_tabs, stages)
    if stages and requested_stage_id:
        requested_stage_uuid = _parse_stage_uuid(requested_stage_id)
        if requested_stage_uuid is not None:
            selected_stage = _find_stage(
                stages, requested_stage_uuid, selected_stage
            )
    return selected_stage


def collect_stage_builder_data(
    party_id: PartyID, tournament_id: Any, context: dict[str, Any]
) -> dict[str, Any]:
    """Return stage builder meta, generation state and preview meta."""
    stages = context['stages']
    stage_builder_meta_by_id = {
        stage.id: build_stage_builder_meta(stage) for stage in stages
    }
    stage_generation_state_by_id = {
        stage.id: build_stage_generation_state(
            stage,
            context['stages_by_id'],
            context['matches_by_stage_lookup'],
        )
        for stage in stages
    }
    stage_builder_container_preview_meta_by_id = {
        stage.id: preview_meta
        for stage in stages
        if (
            preview_meta := build_stage_builder_container_preview_meta(
                party_id, tournament_id, stage
            )
        )
        is not None
    }
    return {
        'stage_builder_meta_by_id': stage_builder_meta_by_id,
        'stage_generation_state_by_id': stage_generation_state_by_id,
        'stage_builder_container_preview_meta_by_id': (
            stage_builder_container_preview_meta_by_id
        ),
    }
