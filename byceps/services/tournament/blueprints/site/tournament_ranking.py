"""
byceps.services.tournament.blueprints.site.tournament_ranking
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ranking of a tournament as the ranking page shows it. Shared by the
site page and the API (standings), so both always agree.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from byceps.services.party.models import PartyID
from byceps.services.tournament.double_grand_final import (
    get_match_results,
)
from byceps.services.tournament.match_queries import (
    get_match_slots,
    get_matches_for_tournament,
)
from byceps.services.tournament.models import (
    Match,
    MatchResult,
    MatchSlot,
    Participant,
    Stage,
    StageType,
)
from byceps.services.tournament.tournament_queries import (
    get_participants_for_tournament,
    get_stages_for_tournament,
)

from .elimination_ranking import rank_by_elimination
from .ranking_helpers import (
    are_all_rankable_matches_completed,
    build_ffa_ranking_rows,
    build_flatout2_ranking_rows,
    build_ranking_rows,
    has_rankable_results,
)
from .ranking_progress import order_ffa_rows_by_progress, PlayedMatches
from .stage_filters import (
    uses_only_ffa_scoring_stages,
    uses_only_flatout2_stages,
    uses_only_swiss_stages,
)
from .stage_render_helpers import _get_ffa_placement_by_slot_no


@dataclass(frozen=True, kw_only=True)
class TournamentRanking:
    participants: list[Participant]
    stages: list[Stage]
    matches: list[Match]
    slots_by_match_id: dict[Any, list[MatchSlot]]
    results_by_match_id: dict[Any, MatchResult]
    rows: list[dict]
    has_data: bool
    is_final: bool
    is_ffa_scoring: bool
    is_flatout2: bool
    is_swiss: bool
    not_entered: list[Participant]


def compute_tournament_ranking(
    party_id: PartyID, tournament_id, *, is_tournament_over: bool = False
) -> TournamentRanking:
    """Only participants that were drawn into a match get a place; the
    others are listed as not entered. The ranking of a tournament that
    is over is final."""
    participants = get_participants_for_tournament(party_id, tournament_id)
    stages = get_stages_for_tournament(party_id, tournament_id)
    matches = get_matches_for_tournament(party_id, tournament_id)
    match_ids = {match.id for match in matches}
    slots_by_match_id = get_match_slots(match_ids)
    results_by_match_id = get_match_results(match_ids)

    is_ffa_scoring = uses_only_ffa_scoring_stages(stages, matches)
    is_flatout2 = uses_only_flatout2_stages(stages, matches)
    is_swiss = uses_only_swiss_stages(stages, matches)
    drawn, not_entered = _split_drawn(participants, slots_by_match_id)
    rows = _build_ranking_rows(
        drawn, stages, matches, slots_by_match_id, results_by_match_id
    )
    rows = rank_by_elimination(
        rows, stages, matches, slots_by_match_id, results_by_match_id
    )
    has_data = has_rankable_results(
        matches, slots_by_match_id, results_by_match_id
    )
    is_final = has_data and (
        is_tournament_over
        or are_all_rankable_matches_completed(matches, slots_by_match_id)
    )

    return TournamentRanking(
        participants=participants,
        stages=stages,
        matches=matches,
        slots_by_match_id=slots_by_match_id,
        results_by_match_id=results_by_match_id,
        rows=rows,
        has_data=has_data,
        is_final=is_final,
        is_ffa_scoring=is_ffa_scoring,
        is_flatout2=is_flatout2,
        is_swiss=is_swiss,
        not_entered=not_entered,
    )


def _split_drawn(participants, slots_by_match_id) -> tuple[list, list]:
    drawn_ids = {
        slot.participant_id
        for slots in slots_by_match_id.values()
        for slot in slots
    }
    drawn = [p for p in participants if p.id in drawn_ids]
    not_entered = [p for p in participants if p.id not in drawn_ids]
    return drawn, not_entered


def _played(
    stages, matches, slots_by_match_id, results_by_match_id
) -> PlayedMatches:
    return PlayedMatches(
        stages=stages,
        matches=matches,
        slots_by_match_id=slots_by_match_id,
        results_by_match_id=results_by_match_id,
    )


def _build_ranking_rows(
    participants, stages, matches, slots_by_match_id, results_by_match_id
) -> list[dict]:
    if uses_only_ffa_scoring_stages(stages, matches):
        rows = build_ffa_ranking_rows(
            participants,
            matches,
            slots_by_match_id,
            results_by_match_id,
            {stage.id: stage for stage in stages},
        )
        return order_ffa_rows_by_progress(
            rows,
            _played(stages, matches, slots_by_match_id, results_by_match_id),
        )

    if uses_only_flatout2_stages(stages, matches):
        rows = build_flatout2_ranking_rows(
            participants,
            matches,
            slots_by_match_id,
            results_by_match_id,
            _get_ffa_placement_by_slot_no,
        )
        return order_ffa_rows_by_progress(
            rows,
            _played(stages, matches, slots_by_match_id, results_by_match_id),
            get_placement_by_slot_no=_get_ffa_placement_by_slot_no,
        )

    return build_ranking_rows(
        participants,
        matches,
        slots_by_match_id,
        results_by_match_id,
        stage_type=(
            StageType.swiss if uses_only_swiss_stages(stages, matches) else None
        ),
    )
