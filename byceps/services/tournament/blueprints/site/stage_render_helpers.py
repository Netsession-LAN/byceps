"""
byceps.services.tournament.blueprints.site.stage_render_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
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
    get_builder_preliminary_display_stages,
    get_builder_preliminary_stages,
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
    preliminary_stages = get_builder_preliminary_stages(stages)
    if not preliminary_stages:
        return []

    matches_by_stage_id = group_matches_by_stage_id(matches)

    sections = []
    for preliminary_stage in preliminary_stages:
        for stage in get_builder_preliminary_display_stages(
            stages, preliminary_stage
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
    return [
        section
        for stage_sections in build_match_sections_by_stage(
            get_builder_main_display_stages(stages), matches, data
        )
        for section in stage_sections
    ]


def build_match_sections_by_stage(
    display_stages, matches, data: MatchRenderData
) -> list[list[dict]]:
    """Return the match overview sections of each of the stages."""
    matches_by_stage_id = group_matches_by_stage_id(matches)
    return [
        _build_stage_match_sections_or_summary(
            stage, matches_by_stage_id.get(stage.id, []), data
        )
        for stage in display_stages
    ]


def _build_stage_match_sections_or_summary(
    stage, stage_matches, data: MatchRenderData
) -> list[dict]:
    stage_sections = _build_stage_public_match_sections(
        stage, stage_matches, data
    )
    if not stage_sections:
        return [
            _build_pending_match_summary_section(stage, f'pending-{stage.id}')
        ]

    return stage_sections
