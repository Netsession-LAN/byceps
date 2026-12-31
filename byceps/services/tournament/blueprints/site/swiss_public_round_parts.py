"""
byceps.services.tournament.blueprints.site.swiss_public_round_parts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

One round of the public Swiss bracket: pools with their matches and the
qualified/eliminated outcomes.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from byceps.services.tournament.score_parsing import (
    parse_numeric_score_value,
)

from .match_render_data import MatchRenderData
from .swiss_public_round_pools import (
    _actual_pool,
    _group_matches_by_record,
    _is_drawn,
    add_round_records,
)
from .swiss_public_round_outcomes import (
    _build_round_outcomes,
    SwissRoundContext,
)


def build_logical_round(
    round_layout, round_matches, context: SwissRoundContext
) -> dict:
    pool_views = _build_pool_views(round_layout, round_matches, context)

    _add_round_points(
        context.cumulative_points_by_participant_id,
        round_matches,
        context.data,
    )

    qualified_outcome, eliminated_outcome = _build_round_outcomes(
        pool_views, context
    )
    add_round_records(
        context.record_by_participant_id, round_matches, context.data
    )

    return {
        'round_no': context.round_no,
        'pools': pool_views,
        'outcomes': [
            outcome
            for outcome in [qualified_outcome, eliminated_outcome]
            if outcome is not None
        ],
    }


# -------------------------------------------------------------------- #
# pools


def _build_pool_views(
    round_layout, round_matches, context: SwissRoundContext
) -> list[dict]:
    """Put the matches into the pools of the layout. Once a round is
    drawn, a match belongs to the pool of the record its participants
    had before the round (the better one, for a participant moved to
    another pool), so the pools show who really plays there."""
    pools = round_layout['pools']
    if not _is_drawn(round_matches, context.data):
        return _slice_into_pools(pools, round_matches, context)

    matches_by_record = _group_matches_by_record(round_matches, context)
    layout_records = [(pool['wins'], pool['losses']) for pool in pools]
    records = [r for r in layout_records if r in matches_by_record]
    records += sorted(set(matches_by_record) - set(records), reverse=True)
    return [
        _build_pool_view(
            _actual_pool(record, matches_by_record.get(record, []), context),
            matches_by_record.get(record, []),
            context,
        )
        for record in records
    ]


def _slice_into_pools(pools, round_matches, context) -> list[dict]:
    match_cursor = 0
    pool_views = []
    for pool in pools:
        pool_matches = round_matches[
            match_cursor : match_cursor + pool['match_count']
        ]
        match_cursor += pool['match_count']
        pool_views.append(_build_pool_view(pool, pool_matches, context))
    return pool_views


def _build_pool_view(pool, pool_matches, context: SwissRoundContext) -> dict:
    round_no = context.round_no
    threshold = context.threshold
    pool_label = f'{pool["wins"]}-{pool["losses"]}'
    pool_items = [
        _build_pool_item(pool_match, pool_label, context)
        for pool_match in pool_matches
    ]

    return {
        'id': f'swiss-round-{round_no}-{pool["wins"]}-{pool["losses"]}',
        'wins': pool['wins'],
        'losses': pool['losses'],
        'row_position': (threshold - 1) + pool['losses'] - pool['wins'],
        'label': pool_label,
        'tone': _get_pool_tone(pool),
        'participant_count': pool['participant_count'],
        'matches': pool_items,
        'winner_target_id': _get_winner_target_id(round_no, pool, threshold),
        'loser_target_id': _get_loser_target_id(round_no, pool, threshold),
    }


def _build_pool_item(
    pool_match, pool_label: str, context: SwissRoundContext
) -> dict:
    data = context.data
    slots = sorted(
        data.slots_by_match_id.get(pool_match.id, []),
        key=lambda slot: slot.slot_no,
    )
    result = data.results_by_match_id.get(pool_match.id)
    slot_scores = data.slot_scores_by_match_id.get(pool_match.id, {})
    slot_views = [
        _build_slot_view(slot, slots, slot_scores, context) for slot in slots
    ]

    return {
        'match': pool_match,
        'slots': slot_views,
        'pool_label': pool_label,
        'result': result,
        'match_label': data.match_labels_by_id.get(
            pool_match.id,
            gettext('Match') + f' #{pool_match.match_no}',
        ),
    }


def _build_slot_view(
    slot, slots, slot_scores, context: SwissRoundContext
) -> dict:
    participant = (
        context.data.participants_by_id.get(slot.participant_id)
        if slot.participant_id
        else None
    )
    is_bye = participant is None and any(
        other_slot.participant_id is not None for other_slot in slots
    )
    source_match_id = None
    if slot.participant_id is not None and context.round_no > 1:
        source_match_id = context.previous_round_match_id_by_participant_id.get(
            slot.participant_id
        )
    return {
        'slot_no': slot.slot_no,
        'participant': participant,
        'source_match_id': source_match_id,
        'is_bye': is_bye,
        'points': slot_scores.get(slot.slot_no),
    }


def _get_pool_tone(pool) -> str:
    if pool['wins'] == 0 and pool['losses'] == 0:
        return 'neutral'
    if pool['wins'] == pool['losses']:
        return 'warning'
    if pool['wins'] > pool['losses']:
        return 'positive'
    return 'danger'


def _get_winner_target_id(round_no, pool, threshold) -> str:
    if pool['wins'] + 1 >= threshold:
        return f'swiss-round-{round_no}-qualified'
    return f'swiss-round-{round_no + 1}-{pool["wins"] + 1}-{pool["losses"]}'


def _get_loser_target_id(round_no, pool, threshold) -> str:
    if pool['losses'] + 1 >= threshold:
        return f'swiss-round-{round_no}-eliminated'
    return f'swiss-round-{round_no + 1}-{pool["wins"]}-{pool["losses"] + 1}'


def _add_round_points(
    cumulative_points_by_participant_id, round_matches, data: MatchRenderData
) -> None:
    for round_match in round_matches:
        slot_scores = data.slot_scores_by_match_id.get(round_match.id, {})
        for slot in data.slots_by_match_id.get(round_match.id, []):
            if slot.participant_id is None:
                continue
            cumulative_points_by_participant_id[slot.participant_id] += (
                parse_numeric_score_value(slot_scores.get(slot.slot_no))
            )


# -------------------------------------------------------------------- #
# outcomes
