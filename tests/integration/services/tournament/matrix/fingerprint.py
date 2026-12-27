"""
A fingerprint of the end state of a lifecycle: stages, matches,
participants, ranking and coins, with IDs replaced by their order and
without timestamps. Two runs that only differ in what must not matter
have the same fingerprint.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import hashlib
import json

from .lifecycle import MatchRow, Record


def fingerprint(record: Record) -> str:
    text = json.dumps(normalized_state(record), sort_keys=True)
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def normalized_state(record: Record) -> dict:
    numbers = _participant_numbers(record)
    stage_numbers = {
        stage.id: index for index, stage in enumerate(_ordered_stages(record))
    }
    return {
        'final_status': record.final_status,
        'statuses_seen': list(record.statuses_seen),
        'stages': [
            [stage.type.value, stage.status.value]
            for stage in _ordered_stages(record)
        ],
        'matches': sorted(
            _match_state(match, stage_numbers, numbers)
            for match in record.matches
        ),
        'participants': sorted(
            [numbers.get(p.id, -1), p.status.value, p.checkin_state.value]
            for p in record.participants
        ),
        'ranking': [
            [row['rank'], numbers.get(row['participant_id'], -1)]
            for row in record.ranking_rows
        ],
        'coins': _coin_state(record),
        'transitions': sorted(list(t) for t in record.transitions),
        # The messages contain generated names; their number is enough.
        'error_count': len(record.errors),
    }


def _ordered_stages(record: Record) -> list:
    return sorted(record.stages, key=lambda stage: stage.order_no)


def _participant_numbers(record: Record) -> dict:
    return {
        entrant.participant_id: index
        for index, entrant in enumerate(record.entrants)
    }


def _match_state(match: MatchRow, stage_numbers: dict, numbers: dict) -> list:
    return [
        stage_numbers.get(match.stage_id, -1),
        match.round_no,
        match.match_no,
        match.state,
        [[slot_no, numbers.get(pid, -1)] for slot_no, pid in match.slots],
        match.winner_slot,
    ]


def _coin_state(record: Record) -> list:
    numbers = {}
    for index, entrant in enumerate(record.entrants):
        for position, member in enumerate(entrant.members):
            numbers[member.id] = [index, position]
    return sorted(
        [numbers.get(user_id, [-1, -1]), sorted(kinds.items())]
        for user_id, kinds in record.coin_deltas.items()
    )
