"""
byceps.services.tournament.blueprints.site.swiss_public_round_pools
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The pools of a drawn round of the public Swiss bracket by the records
the participants had before the round, and the records after it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .match_render_data import MatchRenderData


def _match_participant_ids(round_match, data: MatchRenderData) -> list:
    return [
        slot.participant_id
        for slot in data.slots_by_match_id.get(round_match.id, [])
        if slot.participant_id is not None
    ]


def _is_drawn(round_matches, data: MatchRenderData) -> bool:
    return any(_match_participant_ids(m, data) for m in round_matches)


def _group_matches_by_record(round_matches, context) -> dict:
    records = context.record_by_participant_id
    matches_by_record: dict = {}
    for round_match in round_matches:
        participant_ids = _match_participant_ids(round_match, context.data)
        if not participant_ids:
            continue
        record = max(
            (records.get(pid, (0, 0)) for pid in participant_ids),
            key=lambda record: (record[0] - record[1], record[0]),
        )
        matches_by_record.setdefault(record, []).append(round_match)
    return matches_by_record


def _actual_pool(record, pool_matches, context) -> dict:
    participant_ids = {
        pid
        for pool_match in pool_matches
        for pid in _match_participant_ids(pool_match, context.data)
    }
    return {
        'wins': record[0],
        'losses': record[1],
        'participant_count': len(participant_ids),
        'match_count': len(pool_matches),
    }


def add_round_records(
    record_by_participant_id, round_matches, data: MatchRenderData
) -> None:
    """Add the decided matches of the round to the records."""
    for round_match in round_matches:
        result = data.results_by_match_id.get(round_match.id)
        if result is None or result.winner_slot is None:
            continue
        for slot in data.slots_by_match_id.get(round_match.id, []):
            if slot.participant_id is None:
                continue
            wins, losses = record_by_participant_id.get(
                slot.participant_id, (0, 0)
            )
            if slot.slot_no == result.winner_slot:
                wins += 1
            else:
                losses += 1
            record_by_participant_id[slot.participant_id] = (wins, losses)
