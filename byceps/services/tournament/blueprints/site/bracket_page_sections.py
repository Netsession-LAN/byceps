"""
byceps.services.tournament.blueprints.site.bracket_page_sections
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Kinds of a tournament (by its stages) and the sections of the public
bracket and match overview pages that depend on them.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass

from .builder_display_helpers import get_builder_main_display_stages
from .match_render_data import MatchRenderData
from .round_based_public_rendering import build_match_overview_sections
from .round_robin_groups_display import add_round_robin_groups
from .stage_filters import (
    uses_only_ffa_scoring_stages,
    uses_only_ffa_single_elimination_stages,
    uses_only_flatout2_stages,
    uses_only_round_based_duel_stages,
    uses_only_swiss_stages,
)
from .stage_render_ffa_bracket import (
    build_ffa_single_elimination_bracket_sections,
)
from .stage_render_ffa_matches import build_ffa_match_sections
from .stage_render_helpers import (
    build_builder_main_stage_bracket_sections,
    build_builder_main_stage_match_sections,
)
from .swiss_public_rendering import build_swiss_bracket_sections


@dataclass(frozen=True, kw_only=True)
class TournamentKinds:
    is_ffa_scoring: bool
    is_ffa_single_elimination: bool
    is_flatout2: bool
    is_swiss: bool
    is_round_based_duel: bool

    @property
    def is_ffa_match_overview(self) -> bool:
        return self.is_ffa_scoring or self.is_ffa_single_elimination


def detect_tournament_kinds(stages, matches) -> TournamentKinds:
    return TournamentKinds(
        is_ffa_scoring=uses_only_ffa_scoring_stages(stages, matches),
        is_ffa_single_elimination=uses_only_ffa_single_elimination_stages(
            stages, matches
        ),
        is_flatout2=uses_only_flatout2_stages(stages, matches),
        is_swiss=uses_only_swiss_stages(stages, matches),
        is_round_based_duel=uses_only_round_based_duel_stages(stages, matches),
    )


def build_bracket_page_sections(
    matches, bracket_sections, data: MatchRenderData, kinds: TournamentKinds
) -> dict:
    """Return the FFA, FFA single elimination, Swiss and round based
    sections of the bracket page.
    """
    ffa_match_sections = (
        build_ffa_match_sections(matches, data)
        if kinds.is_ffa_scoring and not kinds.is_ffa_single_elimination
        else []
    )
    ffa_single_elimination_bracket_sections = (
        _build_ffa_single_elimination_bracket_sections(matches, data)
        if kinds.is_ffa_single_elimination
        else []
    )
    swiss_bracket_sections = (
        build_swiss_bracket_sections(matches, data) if kinds.is_swiss else []
    )
    round_based_match_sections = (
        build_match_overview_sections(bracket_sections, data)
        if kinds.is_round_based_duel and not kinds.is_swiss
        else []
    )
    add_round_robin_groups(
        round_based_match_sections,
        data.stages_by_id,
        data.slots_by_match_id,
        data.results_by_match_id,
        data.participants_by_id,
    )
    return {
        'ffa_match_sections': ffa_match_sections,
        'round_based_match_sections': round_based_match_sections,
        'ffa_single_elimination_bracket_sections': (
            ffa_single_elimination_bracket_sections
        ),
        'swiss_bracket_sections': swiss_bracket_sections,
    }


def _build_ffa_single_elimination_bracket_sections(
    matches, data: MatchRenderData
) -> list:
    return build_ffa_single_elimination_bracket_sections(
        matches,
        data.slots_by_match_id,
        data.results_by_match_id,
        data.match_labels_by_id,
        data.stages_by_id,
    )


def build_builder_bracket_sections(
    stages, matches, data: MatchRenderData, kinds: TournamentKinds
) -> list:
    if not _shows_builder_bracket_sections(stages, kinds):
        return []

    return build_builder_main_stage_bracket_sections(
        stages,
        matches,
        data.slots_by_match_id,
        data.results_by_match_id,
        data.participants_by_id,
    )


def _shows_builder_bracket_sections(stages, kinds: TournamentKinds) -> bool:
    return (
        bool(get_builder_main_display_stages(stages))
        and not kinds.is_flatout2
        and not kinds.is_swiss
    )


def build_match_page_sections(
    stages, matches, bracket_sections, data: MatchRenderData
) -> tuple[list, list]:
    """Return the match sections and the builder stage match sections
    of the match overview page.
    """
    kinds = detect_tournament_kinds(stages, matches)
    if kinds.is_ffa_match_overview or kinds.is_flatout2:
        match_sections = build_ffa_match_sections(matches, data)
    else:
        match_sections = build_match_overview_sections(bracket_sections, data)

    builder_stage_match_sections = []
    if get_builder_main_display_stages(stages) and not kinds.is_flatout2:
        builder_stage_match_sections = build_builder_main_stage_match_sections(
            stages, matches, data
        )

    if builder_stage_match_sections:
        match_sections = builder_stage_match_sections

    return match_sections, builder_stage_match_sections
