"""
byceps.services.tournament.ffa_qualifiers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Qualifiers from FFA knockout stages (best placements per match).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from byceps.database import db

from .dbmodels import (
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
)
from .models import (
    MatchID,
    ParticipantID,
)


def get_ffa_single_elimination_qualifier_ids(
    source_match_id: MatchID,
    source_match_slots: list[DbTournamentMatchSlot],
    qualifier_count: int,
) -> list[ParticipantID]:
    if qualifier_count < 1:
        return []

    filled_slots = [
        slot for slot in source_match_slots if slot.participant_id is not None
    ]
    if not filled_slots:
        return []

    db_result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=source_match_id)
    )

    placements_by_slot_no = _get_ffa_placements_by_slot_no(
        db_result, filled_slots
    )

    sorted_slots = sorted(
        filled_slots,
        key=lambda slot: _get_ffa_qualifier_sort_key(
            slot, placements_by_slot_no, db_result
        ),
    )

    participant_ids = [
        slot.participant_id
        for slot in sorted_slots
        if slot.participant_id is not None
    ]
    return participant_ids[:qualifier_count]


def _get_ffa_placements_by_slot_no(
    db_result: DbTournamentMatchResult | None,
    filled_slots: list[DbTournamentMatchSlot],
) -> dict[int, int]:
    placements_by_slot_no: dict[int, int] = {}
    raw_placements = _get_ffa_raw_placements(db_result)
    if raw_placements is None:
        return placements_by_slot_no

    for slot in filled_slots:
        raw_value = raw_placements.get(str(slot.slot_no))
        if raw_value is None:
            raw_value = raw_placements.get(slot.slot_no)
        try:
            placements_by_slot_no[slot.slot_no] = int(raw_value)
        except TypeError, ValueError:
            continue

    return placements_by_slot_no


def _get_ffa_qualifier_sort_key(
    slot: DbTournamentMatchSlot,
    placements_by_slot_no: dict[int, int],
    db_result: DbTournamentMatchResult | None,
) -> tuple[int, int, int]:
    return (
        placements_by_slot_no.get(slot.slot_no, 999_999),
        0
        if db_result is not None and db_result.winner_slot == slot.slot_no
        else 1,
        slot.slot_no,
    )


def _get_ffa_raw_placements(
    db_result: DbTournamentMatchResult | None,
) -> dict[Any, Any] | None:
    if db_result is None or not isinstance(db_result.ranking_json, dict):
        return None

    raw_placements = db_result.ranking_json.get('placements')
    if not isinstance(raw_placements, dict):
        return None

    return raw_placements
