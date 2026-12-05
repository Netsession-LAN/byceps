"""
byceps.services.tournament.blueprints.site.preliminary_ranking_order
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The order of the ranking rows on the preliminaries page for a stage
that an extension ranks (see `stage_ranking.register_stage_ranker`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.stage_ranking import rank_by_extension


def order_rows_as_ranked_by_extension(stage, rows: list[dict]) -> list[dict]:
    """List the participants of a stage an extension ranks in that order,
    once its ranking is known. Other stages keep their rows."""
    if stage is None or not rows:
        return rows

    ranking_result = rank_by_extension(stage.id, stage.tournament_id)
    if ranking_result is None or ranking_result.is_err():
        return rows

    position_by_id = {
        participant_id: position
        for position, participant_id in enumerate(ranking_result.unwrap())
    }
    unranked_position = len(position_by_id)
    ordered_rows = sorted(
        rows,
        key=lambda row: position_by_id.get(
            row['participant'].id, unranked_position
        ),
    )
    return [
        {**row, 'rank': rank} for rank, row in enumerate(ordered_rows, start=1)
    ]
