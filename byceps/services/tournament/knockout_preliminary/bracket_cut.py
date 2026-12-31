"""
byceps.services.tournament.knockout_preliminary.bracket_cut
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A single elimination bracket that ends with the round after which a
given number of participants is left. The match for third place is
dropped with the rounds after it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.engines.base import MatchSpec


def get_bracket_size(participant_count: int) -> int:
    """Return the size of the bracket: the next power of two."""
    size = 2
    while size < participant_count:
        size *= 2
    return size


def get_last_round_no(bracket_size: int, remaining: int) -> int:
    """Return the round after which `remaining` participants are left
    (0 if that many are left before the first round)."""
    round_no = 0
    left = bracket_size
    while left > remaining:
        left //= 2
        round_no += 1
    return round_no


def cut_bracket(
    specs: list[MatchSpec], participant_count: int, remaining: int
) -> list[MatchSpec]:
    """Return the matches of the rounds up to the one after which
    `remaining` participants are left."""
    last_round_no = get_last_round_no(
        get_bracket_size(participant_count), remaining
    )
    return [spec for spec in specs if spec.round_no <= last_round_no]


def count_played_matches(
    participant_count: int,
    remaining: int | None,
    *,
    with_third_place: bool,
) -> int:
    """Return the matches that are played (byes are not): every match
    sends one participant home."""
    if participant_count < 2:
        return 0
    if remaining is not None:
        return max(participant_count - remaining, 0)

    third_place = 1 if with_third_place and participant_count >= 4 else 0
    return participant_count - 1 + third_place
