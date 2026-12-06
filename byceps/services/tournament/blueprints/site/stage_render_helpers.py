"""
byceps.services.tournament.blueprints.site.stage_render_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from . import builder_flatout2_placeholders
from .bracket_helpers import build_bracket_data, build_bracket_sections
from .builder_display_helpers import (
    get_builder_main_display_stages,
)
from .builder_helpers import (
    build_pending_builder_round_summary_lines,
    get_builder_container_child_stages,
    get_materialized_builder_container_stages,
)
from .match_render_data import MatchRenderData
from .round_based_public_rendering import build_match_overview_sections
from .stage_filters import (
    _is_flatout2_stage,
    is_ffa_single_elimination_stage,
)
from .stage_render_bracket_sections import (
    build_builder_main_stage_bracket_sections as build_builder_main_stage_bracket_sections,
)
from .stage_render_ffa_match_details import (
    _get_ffa_placement_by_slot_no as _get_ffa_placement_by_slot_no,
    build_ffa_match_detail_rows as build_ffa_match_detail_rows,
)
from .stage_render_ffa_matches import build_ffa_match_sections
from .stage_render_grouping import group_matches_by_stage_id
from .stage_render_team_history import (
    build_team_history_rows as build_team_history_rows,
)


def _build_stage_public_match_sections(
    stage, stage_matches, data: MatchRenderData
):
    if not stage_matches:
        if _is_flatout2_stage(stage):
            return builder_flatout2_placeholders._build_flatout2_placeholder_match_sections(
                stage
            )
        return []

    if is_ffa_single_elimination_stage(stage):
        return build_ffa_match_sections(stage_matches, data)

    stage_bracket = build_bracket_data(
        stage_matches,
        data.slots_by_match_id,
        data.participants_by_id,
    )
    return build_match_overview_sections(
        build_bracket_sections(stage_bracket, data.match_labels_by_id),
        data,
    )


def _build_pending_match_summary_section(stage, key: str) -> dict:
    return {
        'kind': 'summary',
        'key': key,
        'title': stage.name,
        'presentation': 'summary',
        'lines': build_pending_builder_round_summary_lines(stage),
    }


def build_builder_preliminary_match_sections(
    stages, matches, data: MatchRenderData
):
    preliminary_containers = get_materialized_builder_container_stages(
        stages, role='preliminary'
    )
    if not preliminary_containers:
        return []

    matches_by_stage_id = group_matches_by_stage_id(matches)

    sections = []
    for container_stage in preliminary_containers:
        for stage in get_builder_container_child_stages(
            stages, container_stage
        ):
            section = _build_preliminary_stage_section(
                stage, matches_by_stage_id.get(stage.id, []), data
            )
            if section is not None:
                sections.append(section)

    return sections


def _build_preliminary_stage_section(
    stage, stage_matches, data: MatchRenderData
) -> dict | None:
    if not stage_matches:
        return _build_pending_match_summary_section(stage, str(stage.id))

    stage_match_sections = _build_stage_public_match_sections(
        stage, stage_matches, data
    )
    if not stage_match_sections:
        return None

    combined_rounds = []
    presentation = 'duel'
    for subsection in stage_match_sections:
        combined_rounds.extend(subsection['rounds'])
        presentation = subsection.get('presentation', presentation)

    return {
        'kind': 'matches',
        'key': str(stage.id),
        'title': stage.name,
        'presentation': presentation,
        'rounds': combined_rounds,
    }


def build_builder_main_stage_match_sections(
    stages, matches, data: MatchRenderData
):
    main_stages = get_builder_main_display_stages(stages)
    if not main_stages:
        return []

    matches_by_stage_id = group_matches_by_stage_id(matches)

    sections = []
    for stage in main_stages:
        stage_matches = matches_by_stage_id.get(stage.id, [])
        stage_sections = _build_stage_public_match_sections(
            stage, stage_matches, data
        )
        if not stage_sections:
            sections.append(
                _build_pending_match_summary_section(
                    stage, f'pending-{stage.id}'
                )
            )
            continue

        sections.extend(stage_sections)

    return sections
