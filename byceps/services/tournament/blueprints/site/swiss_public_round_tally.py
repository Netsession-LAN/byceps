"""
byceps.services.tournament.blueprints.site.swiss_public_round_tally
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who qualifies and who drops out in a round of the public Swiss
bracket, each by their own record.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .match_render_data import MatchRenderData


def _collect_round_outcome_participants(
    pool_views, threshold, data: MatchRenderData, records=None
) -> tuple[int, int, list, list]:
    """Return how many qualify and drop out in the round, and who did so
    already. Each participant counts by their own record, also when they
    play in a pool of another record."""
    tally = _OutcomeTally(threshold=threshold, records=records or {})
    for pool_view in pool_views:
        for pool_item in pool_view['matches']:
            _tally_match(tally, pool_item['match'], data)

    return (
        len(tally.qualified_ids) + tally.pending_qualified,
        len(tally.eliminated_ids) + tally.pending_eliminated,
        tally.qualified_ids,
        tally.eliminated_ids,
    )


@dataclass(kw_only=True)
class _OutcomeTally:
    threshold: int
    records: dict
    qualified_ids: list = field(default_factory=list)
    eliminated_ids: list = field(default_factory=list)
    pending_qualified: int = 0
    pending_eliminated: int = 0

    def can_qualify(self, participant_id) -> bool:
        return self.records.get(participant_id, (0, 0))[0] + 1 >= self.threshold

    def can_drop_out(self, participant_id) -> bool:
        return self.records.get(participant_id, (0, 0))[1] + 1 >= self.threshold


def _tally_match(tally: _OutcomeTally, pool_match, data: MatchRenderData):
    slots = data.slots_by_match_id.get(pool_match.id, [])
    result = data.results_by_match_id.get(pool_match.id)
    if result is None or result.winner_slot is None:
        _tally_pending(tally, slots)
    else:
        _tally_decided(tally, slots, result)


def _tally_pending(tally: _OutcomeTally, slots) -> None:
    participant_ids = [s.participant_id for s in slots if s.participant_id]
    if any(map(tally.can_qualify, participant_ids)):
        tally.pending_qualified += 1
    if len(participant_ids) > 1 and any(
        map(tally.can_drop_out, participant_ids)
    ):
        tally.pending_eliminated += 1


def _tally_decided(tally: _OutcomeTally, slots, result) -> None:
    winner_slot, loser_slots = _split_winner_and_loser_slots(slots, result)
    winner_ids: list = []
    _append_winner_participant_id(winner_ids, winner_slot)
    tally.qualified_ids.extend(filter(tally.can_qualify, winner_ids))
    loser_ids: list = []
    _extend_loser_participant_ids(loser_ids, loser_slots)
    tally.eliminated_ids.extend(filter(tally.can_drop_out, loser_ids))


def _split_winner_and_loser_slots(slots, result):
    slot_by_no = {slot.slot_no: slot for slot in slots}
    winner_slot = slot_by_no.get(result.winner_slot)
    loser_slots = [
        slot
        for slot in slots
        if slot.slot_no != result.winner_slot
        and slot.participant_id is not None
    ]
    return winner_slot, loser_slots


def _extend_loser_participant_ids(participant_ids: list, loser_slots) -> None:
    participant_ids.extend(
        slot.participant_id
        for slot in loser_slots
        if slot.participant_id is not None
    )


def _append_winner_participant_id(participant_ids: list, winner_slot) -> None:
    if winner_slot is not None and winner_slot.participant_id is not None:
        participant_ids.append(winner_slot.participant_id)
