"""
byceps.services.tournament.blueprints.site.routes_bracket
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tournament bracket and match overview.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import (
    g,
    request,
)

from byceps.services.tournament.match_queries import (
    get_matches_for_tournament,
)
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)
from byceps.util.framework.templating import templated

from .blueprint import blueprint
from .bracket_helpers import build_bracket_data, build_bracket_sections
from .bracket_page_sections import (
    build_bracket_page_sections,
    build_builder_bracket_sections,
    build_match_page_sections,
    detect_tournament_kinds,
    TournamentKinds,
)
from .builder_display_helpers import select_matches_for_public_bracket
from .builder_helpers import get_materialized_builder_container_stages
from .common import (
    _get_tournament_or_404,
    get_main_nav_current_page_id,
)
from .match_render_data import MatchRenderData
from .presentation_helpers import (
    select_builder_stage_section,
)
from .public_match_page_data import (
    index_stages_by_id,
    load_match_render_data,
)
from .stage_filters import (
    uses_only_ffa_scoring_stages,
    uses_only_ffa_simple_stages,
    uses_only_ffa_single_elimination_stages,
    uses_only_flatout2_stages,
)
from .stage_tabs import build_stage_tab_rows


@blueprint.get('/<slug>/bracket')
@templated
def view_bracket(slug):
    tournament = _get_tournament_or_404(slug)
    stages, matches, data = _load_tournament_matches(tournament)
    bracket = build_bracket_data(
        select_matches_for_public_bracket(stages, matches),
        data.slots_by_match_id,
        data.participants_by_id,
    )
    bracket_sections = build_bracket_sections(bracket, data.match_labels_by_id)
    kinds = detect_tournament_kinds(stages, matches)
    builder_stage_bracket_sections = build_builder_bracket_sections(
        stages, matches, data, kinds
    )
    selected_builder_bracket_section, builder_bracket_tab_rows = (
        _select_builder_bracket_tab(tournament, builder_stage_bracket_sections)
    )

    return {
        'tournament': tournament,
        'matches': matches,
        **_build_render_data_context(data),
        'slot_scores_by_match_id': data.slot_scores_by_match_id,
        'bracket': bracket,
        'bracket_sections': bracket_sections,
        **_build_bracket_kind_flags(
            kinds, bool(builder_stage_bracket_sections)
        ),
        **build_bracket_page_sections(matches, bracket_sections, data, kinds),
        'builder_stage_bracket_sections': builder_stage_bracket_sections,
        'selected_builder_bracket_section': selected_builder_bracket_section,
        'builder_bracket_tab_rows': builder_bracket_tab_rows,
        **_build_tab_flags(stages, matches, kinds.is_flatout2),
        'current_page': get_main_nav_current_page_id(),
        'current_tournament_page': 'bracket',
    }


@blueprint.get('/<slug>/matches')
@templated
def view_matches(slug):
    tournament = _get_tournament_or_404(slug)
    stages, matches, data = _load_tournament_matches(tournament)
    bracket = build_bracket_data(
        matches, data.slots_by_match_id, data.participants_by_id
    )
    bracket_sections = build_bracket_sections(bracket, data.match_labels_by_id)
    match_sections, builder_stage_match_sections = build_match_page_sections(
        stages, matches, bracket_sections, data
    )
    is_ffa_scoring_tournament = uses_only_ffa_scoring_stages(stages, matches)
    is_flatout2_tournament = uses_only_flatout2_stages(stages, matches)

    return {
        'tournament': tournament,
        'matches': matches,
        'match_sections': match_sections,
        'builder_stage_match_sections': builder_stage_match_sections,
        'selected_builder_match_section': None,
        'builder_match_tab_rows': [],
        **_build_render_data_context(data),
        'is_ffa_scoring_tournament': is_ffa_scoring_tournament,
        'is_ffa_match_overview_tournament': (
            is_ffa_scoring_tournament
            or uses_only_ffa_single_elimination_stages(stages, matches)
        ),
        'is_flatout2_tournament': is_flatout2_tournament,
        **_build_tab_flags(stages, matches, is_flatout2_tournament),
        'current_page': get_main_nav_current_page_id(),
        'current_tournament_page': 'matches',
    }


def _load_tournament_matches(tournament):
    stages = get_stages_for_tournament(g.party.id, tournament.id)
    matches = get_matches_for_tournament(g.party.id, tournament.id)
    data = load_match_render_data(matches, index_stages_by_id(stages))
    return stages, matches, data


def _build_render_data_context(data: MatchRenderData) -> dict:
    return {
        'slots_by_match_id': data.slots_by_match_id,
        'results_by_match_id': data.results_by_match_id,
        'participants_by_id': data.participants_by_id,
        'users_by_id': data.users_by_id,
        'match_labels_by_id': data.match_labels_by_id,
        'skipped_double_grand_final_match_ids': data.skipped_match_ids,
    }


def _build_bracket_kind_flags(
    kinds: TournamentKinds, has_builder_sections: bool
) -> dict:
    """Builder stage brackets replace the FFA brackets."""
    return {
        'is_ffa_scoring_tournament': (
            False if has_builder_sections else kinds.is_ffa_scoring
        ),
        'is_ffa_single_elimination_tournament': (
            False if has_builder_sections else kinds.is_ffa_single_elimination
        ),
        'is_ffa_match_overview_tournament': kinds.is_ffa_match_overview,
        'is_flatout2_tournament': kinds.is_flatout2,
        'is_swiss_tournament': kinds.is_swiss,
        'is_round_based_duel_tournament': kinds.is_round_based_duel,
    }


def _build_tab_flags(stages, matches, is_flatout2_tournament) -> dict:
    return {
        'hide_bracket_tab': uses_only_ffa_simple_stages(stages, matches),
        'show_preliminaries_tab': _shows_preliminaries_tab(
            stages, is_flatout2_tournament
        ),
    }


def _select_builder_bracket_tab(tournament, builder_stage_bracket_sections):
    if not builder_stage_bracket_sections:
        return None, []

    selected_builder_bracket_section = select_builder_stage_section(
        builder_stage_bracket_sections,
        request.args.get('stage'),
    )
    builder_bracket_tab_rows = build_stage_tab_rows(
        'tournament.view_bracket',
        tournament.slug,
        builder_stage_bracket_sections,
        selected_builder_bracket_section,
    )
    return selected_builder_bracket_section, builder_bracket_tab_rows


def _shows_preliminaries_tab(stages, is_flatout2_tournament) -> bool:
    return (
        bool(
            get_materialized_builder_container_stages(
                stages, role='preliminary'
            )
        )
        and not is_flatout2_tournament
    )
