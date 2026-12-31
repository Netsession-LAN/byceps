"""
byceps.services.tournament.blueprints.site.swiss_public_round_outcomes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Outcome boxes (qualified, eliminated) of a logical Swiss round.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from flask_babel import gettext

from .match_render_data import MatchRenderData
from .swiss_public_round_tally import _collect_round_outcome_participants
from .participant_display import get_participant_image


@dataclass(frozen=True, kw_only=True)
class SwissRoundContext:
    round_no: int
    threshold: int
    previous_round_match_id_by_participant_id: dict[Any, Any]
    cumulative_points_by_participant_id: dict[Any, int]
    data: MatchRenderData
    # The record (wins, losses) of each participant before the round.
    record_by_participant_id: dict[Any, tuple[int, int]]


def _build_round_outcomes(
    pool_views, context: SwissRoundContext
) -> tuple[dict | None, dict | None]:
    (
        qualified_count,
        eliminated_count,
        qualified_participant_ids,
        eliminated_participant_ids,
    ) = _collect_round_outcome_participants(
        pool_views,
        context.threshold,
        context.data,
        context.record_by_participant_id,
    )

    qualified_outcome = None
    eliminated_outcome = None
    if qualified_count:
        qualified_outcome = _build_qualified_outcome(
            pool_views,
            qualified_count,
            qualified_participant_ids,
            context,
        )
    if eliminated_count:
        eliminated_outcome = _build_eliminated_outcome(
            pool_views,
            eliminated_count,
            eliminated_participant_ids,
            context,
        )
    return qualified_outcome, eliminated_outcome


def _build_qualified_outcome(
    pool_views,
    qualified_count,
    qualified_participant_ids,
    context: SwissRoundContext,
) -> dict:
    round_no = context.round_no
    threshold = context.threshold
    qualified_source_row_position = next(
        (
            pool_view['row_position']
            for pool_view in pool_views
            if pool_view['wins'] + 1 >= threshold
        ),
        0,
    )
    qualified_row_position = qualified_source_row_position - 0.85
    return {
        'id': f'swiss-round-{round_no}-qualified',
        'label': gettext('Advance'),
        'tone': 'qualified',
        'count': qualified_count,
        'participants': _build_outcome_participant_rows(
            qualified_participant_ids,
            context.cumulative_points_by_participant_id,
            context.data,
        ),
        'pending_count': max(
            0,
            qualified_count - len(set(qualified_participant_ids)),
        ),
        'row_position': qualified_row_position,
    }


def _build_eliminated_outcome(
    pool_views,
    eliminated_count,
    eliminated_participant_ids,
    context: SwissRoundContext,
) -> dict:
    round_no = context.round_no
    threshold = context.threshold
    eliminated_source_row_position = next(
        (
            pool_view['row_position']
            for pool_view in pool_views
            if pool_view['losses'] + 1 >= threshold
        ),
        (threshold - 1) * 2,
    )
    eliminated_row_position = eliminated_source_row_position + 0.85
    return {
        'id': f'swiss-round-{round_no}-eliminated',
        'label': gettext('Out'),
        'tone': 'eliminated',
        'count': eliminated_count,
        'participants': _build_outcome_participant_rows(
            eliminated_participant_ids,
            context.cumulative_points_by_participant_id,
            context.data,
        ),
        'pending_count': max(
            0,
            eliminated_count - len(set(eliminated_participant_ids)),
        ),
        'row_position': eliminated_row_position,
    }


def _build_outcome_participant_rows(
    participant_ids: list[UUID],
    cumulative_points_by_participant_id: dict,
    data: MatchRenderData,
) -> list[dict]:
    rows = []
    seen_participant_ids = set()
    for participant_id in participant_ids:
        if participant_id in seen_participant_ids:
            continue
        seen_participant_ids.add(participant_id)

        participant = data.participants_by_id.get(participant_id)
        if participant is None:
            continue

        rows.append(
            _build_outcome_participant_row(
                participant,
                cumulative_points_by_participant_id.get(participant_id, 0),
                data.users_by_id,
            )
        )

    rows.sort(
        key=lambda item: (
            -item['points_value'],
            item['participant'].name.lower(),
        )
    )
    return rows


def _build_outcome_participant_row(participant, points, users_by_id) -> dict:
    image_url, image_alt = get_participant_image(participant, users_by_id)
    return {
        'participant': participant,
        'image_url': image_url,
        'image_alt': image_alt,
        'points': str(points),
        'points_value': points,
    }
