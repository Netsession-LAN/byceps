"""
byceps.services.tournament.blueprints.site.ranking_stage_values
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The values of a free-for-all stage per participant that order the
ranking within the same progress (see `ranking_progress`): the points
of the stage, or for FlatOut 2 the wins and the best placement.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass

from .ranking_helpers import build_ffa_ranking_rows, build_flatout2_ranking_rows
from .ranking_row_helpers import flatout2_ranking_sort_key, UNKNOWN_PLACEMENT


@dataclass(frozen=True, kw_only=True)
class RankingInput:
    participants: list
    stages_by_id: dict
    matches: list
    slots_by_match_id: dict
    results_by_match_id: dict


def collect_stage_values(data: RankingInput, get_placement_by_slot_no) -> dict:
    """Map (stage ID, participant ID) to the values of that stage."""
    if get_placement_by_slot_no is None:
        return _collect_stage_values(data)
    return _collect_flatout2_stage_values(data, get_placement_by_slot_no)


def _collect_stage_values(data: RankingInput) -> dict:
    """Map (stage ID, participant ID) to the points of that stage."""
    values = {}
    for stage_id in data.stages_by_id:
        stage_matches = [m for m in data.matches if m.stage_id == stage_id]
        if not stage_matches:
            continue
        stage_rows = build_ffa_ranking_rows(
            data.participants,
            stage_matches,
            data.slots_by_match_id,
            data.results_by_match_id,
            data.stages_by_id,
        )
        for row in stage_rows:
            values[(stage_id, row['participant'].id)] = (
                -row['total_points'],
                -row['points'],
                -row['kills'],
                row['placement']
                if row['placement'] is not None
                else UNKNOWN_PLACEMENT,
            )
    return values


def _collect_flatout2_stage_values(
    data: RankingInput, get_placement_by_slot_no
) -> dict:
    """Map (stage ID, participant ID) to wins and best placement in that
    stage."""
    values = {}
    for stage_id in data.stages_by_id:
        stage_matches = [m for m in data.matches if m.stage_id == stage_id]
        stage_rows = build_flatout2_ranking_rows(
            data.participants,
            stage_matches,
            data.slots_by_match_id,
            data.results_by_match_id,
            get_placement_by_slot_no,
        )
        for row in stage_rows:
            values[(stage_id, row['participant'].id)] = (
                flatout2_ranking_sort_key(row)[:2]
            )
    return values
