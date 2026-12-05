"""
byceps.services.tournament.blueprints.site.builder_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.generation_participants import (
    is_builder_preliminary_skipped,
)


def _get_raw_builder_container_child_stage_ids(settings) -> list:
    raw_stage_ids = settings.get('builder_materialized_stage_ids') or []
    if raw_stage_ids or settings.get('builder_role') != 'preliminary':
        return raw_stage_ids

    return settings.get('builder_materialized_group_stage_ids') or []


def get_builder_container_child_stage_ids(stage) -> list[str]:
    settings = stage.settings or {}
    raw_stage_ids = _get_raw_builder_container_child_stage_ids(settings)
    return [str(stage_id) for stage_id in raw_stage_ids if stage_id]


def is_materialized_builder_container_stage(stage) -> bool:
    settings = stage.settings or {}
    return settings.get('builder_kind') == 'stage_builder_v1' and bool(
        get_builder_container_child_stage_ids(stage)
    )


def get_materialized_builder_container_stages(
    stages,
    *,
    role: str | None = None,
):
    return [
        stage
        for stage in sorted(stages, key=lambda item: item.order_no)
        if is_materialized_builder_container_stage(stage)
        and (role is None or (stage.settings or {}).get('builder_role') == role)
    ]


def is_builder_preliminary_stage(stage) -> bool:
    settings = stage.settings or {}
    return (
        settings.get('builder_kind') == 'stage_builder_v1'
        and settings.get('builder_role') == 'preliminary'
    )


def get_builder_preliminary_stages(stages):
    """Return the preliminary rounds planned by the stage builder, drawn
    or not, but not those that will not be played because everyone fits
    into the main stage."""
    skipped_stage_ids = {
        str(stage.settings.get('builder_preliminary_stage_id'))
        for stage in stages
        if is_builder_preliminary_skipped(stage)
    }
    return [
        stage
        for stage in sorted(stages, key=lambda item: item.order_no)
        if is_builder_preliminary_stage(stage)
        and str(stage.id) not in skipped_stage_ids
    ]


def get_builder_preliminary_display_stages(stages, preliminary_stage):
    """Return the drawn sub-stages (groups) of a preliminary round, or
    the round itself: before the draw, and for a round without
    sub-stages (Swiss, FFA)."""
    return get_builder_container_child_stages(stages, preliminary_stage) or [
        preliminary_stage
    ]


def get_builder_container_child_stages(stages, container_stage):
    child_stage_ids = set(
        get_builder_container_child_stage_ids(container_stage)
    )
    return [
        stage
        for stage in sorted(stages, key=lambda item: item.order_no)
        if str(stage.id) in child_stage_ids
    ]


def build_pending_builder_round_summary_lines(stage) -> list[str]:
    settings = stage.settings or {}
    source_mode = settings.get('participant_source_mode')
    if source_mode == 'stage_match_qualifiers':
        return [
            gettext(
                'This round starts as soon as the previous round is completed and the qualifiers have been carried over.'
            )
        ]
    if source_mode == 'stage_qualifiers':
        return [
            gettext(
                'This round starts as soon as the previous stage is completed.'
            )
        ]
    if settings.get('builder_role') == 'preliminary':
        return [
            gettext(
                'The preliminary round is drawn when its matches are generated.'
            )
        ]
    return [gettext('This round has not been prepared yet.')]
