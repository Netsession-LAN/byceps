"""
byceps.services.tournament.blueprints.site.ranking_progress
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Order a free-for-all ranking by how far each participant got.

- The last played stage orders the front; earlier stages only order
    the participants that dropped out there.
- In an elimination stage, the last played round orders the front;
    who dropped out earlier follows by round, then by the place in
    the match.
- Within that, the points of the stage decide (FlatOut 2: wins, then
    the best placement in the stage; see `ranking_stage_values`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial

from .ranking_row_ffa_values import _parse_ffa_ranking_values
from .ranking_row_helpers import (
    assign_shared_ranks,
    participant_sort_values,
    UNKNOWN_PLACEMENT,
)
from .ranking_stage_values import collect_stage_values, RankingInput
from .stage_filters import is_ffa_single_elimination_stage


_NOT_REACHED = (1, 0, 0, 0)


@dataclass(frozen=True, kw_only=True)
class PlayedMatches:
    """The stages of a tournament and its matches with their slots and
    results."""

    stages: list
    matches: list
    slots_by_match_id: dict
    results_by_match_id: dict


def order_ffa_rows_by_progress(
    rows: list[dict],
    played: PlayedMatches,
    *,
    get_placement_by_slot_no=None,
) -> list[dict]:
    """Return the rows ordered and ranked by progress.

    With `get_placement_by_slot_no`, the rows are those of FlatOut 2,
    and its stages are valued by wins and best placement."""
    if not rows:
        return rows

    data = _build_input(rows, played)
    stage_values = collect_stage_values(data, get_placement_by_slot_no)
    sort_value = partial(
        _get_progress_value, _collect_reach(data), stage_values
    )
    ordered = sorted(
        (_without_rank(row) for row in rows),
        key=partial(_get_row_sort_key, sort_value),
    )
    return assign_shared_ranks(ordered, sort_value)


def _build_input(rows: list[dict], played: PlayedMatches) -> RankingInput:
    results_by_match_id = played.results_by_match_id
    return RankingInput(
        participants=[row['participant'] for row in rows],
        stages_by_id={stage.id: stage for stage in played.stages},
        matches=[m for m in played.matches if m.id in results_by_match_id],
        slots_by_match_id=played.slots_by_match_id,
        results_by_match_id=results_by_match_id,
    )


def _get_row_sort_key(sort_value, row: dict) -> tuple:
    return (sort_value(row), *participant_sort_values(row))


def _without_rank(row: dict) -> dict:
    return {key: value for key, value in row.items() if key != 'rank'}


def _get_progress_value(reach_by_participant_id, stage_values, row) -> tuple:
    participant_id = row['participant'].id
    reach = reach_by_participant_id.get(participant_id)
    if reach is None:
        return _NOT_REACHED
    values = stage_values.get((reach[0], participant_id), ())
    return (0, *reach[1:], *values)


def _collect_reach(data: RankingInput) -> dict:
    """Map participant ID to (stage ID, -stage order, -round, place)."""
    reach_by_participant_id: dict = {}
    for match in data.matches:
        stage = data.stages_by_id.get(match.stage_id)
        if stage is None:
            continue
        for participant_id, reach in _iter_match_reach(data, match, stage):
            current = reach_by_participant_id.get(participant_id)
            if current is None or reach[1:] < current[1:]:
                reach_by_participant_id[participant_id] = reach
    return reach_by_participant_id


def _iter_match_reach(data: RankingInput, match, stage):
    slots = data.slots_by_match_id.get(match.id, [])
    is_elimination = is_ffa_single_elimination_stage(stage)
    placement_by_slot_no = {}
    if is_elimination:
        placement_by_slot_no, _ = _parse_ffa_ranking_values(
            data.results_by_match_id[match.id], slots
        )
    round_value = -match.round_no if is_elimination else 0
    for slot in slots:
        if slot.participant_id is None:
            continue
        placement = (
            placement_by_slot_no.get(slot.slot_no, UNKNOWN_PLACEMENT)
            if is_elimination
            else 0
        )
        yield (
            slot.participant_id,
            (stage.id, -stage.order_no, round_value, placement),
        )
