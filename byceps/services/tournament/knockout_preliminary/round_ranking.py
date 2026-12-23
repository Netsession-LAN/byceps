"""
byceps.services.tournament.knockout_preliminary.round_ranking
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ranking of a knockout preliminary round by the round each
participant reached.

Who lost later is ranked higher; who never lost (the winner, or
everyone left when the stage stops early) is ranked highest. A bye
counts as reaching the next round, not as a win. The match for third
place orders its two participants. Ties are broken by the seed, then
by the time of the registration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from byceps.services.tournament.models import ParticipantID


NEVER_LOST = 1_000_000
NO_SEED = 1_000_000


@dataclass(frozen=True, kw_only=True)
class RankedMatch:
    round_no: int
    participant_ids: list[ParticipantID]
    winner_id: ParticipantID | None
    # the match for third place, which only losers reach
    is_for_third_place: bool = False


@dataclass(frozen=True, kw_only=True)
class RankedParticipant:
    participant_id: ParticipantID
    seed: int | None
    created_at: datetime


def rank_by_round_reached(
    matches: Iterable[RankedMatch],
    participants: Iterable[RankedParticipant],
) -> list[ParticipantID]:
    lost_in_round: dict[ParticipantID, int] = {}
    third_place_order: dict[ParticipantID, int] = {}
    for match in matches:
        if match.is_for_third_place:
            _note_third_place(third_place_order, match)
            continue
        _note_round_lost(lost_in_round, match)

    def sort_key(participant: RankedParticipant) -> tuple:
        participant_id = participant.participant_id
        return (
            -lost_in_round.get(participant_id, NEVER_LOST),
            third_place_order.get(participant_id, 0),
            participant.seed if participant.seed is not None else NO_SEED,
            participant.created_at,
        )

    return [
        participant.participant_id
        for participant in sorted(participants, key=sort_key)
    ]


def _note_round_lost(
    lost_in_round: dict[ParticipantID, int], match: RankedMatch
) -> None:
    for participant_id in match.participant_ids:
        if participant_id != match.winner_id:
            lost_in_round[participant_id] = match.round_no


def _note_third_place(
    third_place_order: dict[ParticipantID, int], match: RankedMatch
) -> None:
    for participant_id in match.participant_ids:
        third_place_order[participant_id] = (
            0 if participant_id == match.winner_id else 1
        )


def get_winner_id(
    participant_ids_by_slot_no: dict[int, ParticipantID | None],
    winner_slot: int | None,
) -> ParticipantID | None:
    """Return the winner of a completed match: the one in the winning
    slot, or the only participant of a bye."""
    if winner_slot is not None:
        return participant_ids_by_slot_no.get(winner_slot)

    present = [pid for pid in participant_ids_by_slot_no.values() if pid]
    return present[0] if len(present) == 1 else None
