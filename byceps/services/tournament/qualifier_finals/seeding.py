"""
byceps.services.tournament.qualifier_finals.seeding
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The seeding of the qualifiers by rank: first the winners of all source
stages, then all runners-up, and so on. Within a place, the sources are
arranged so that participants of the same source meet as late as
possible in a single elimination bracket.

The winners keep the order of their sources (seed 1 is the winner of
the first source). Each further place is first arranged one seed after
the other – the source whose participants are farthest away in the
bracket comes first –, then improved by swapping two seeds of the same
place as long as that lets participants of the same source meet later.
With 2^a sources of 2^b qualifiers each, no two participants of the
same source can meet before round a + 1.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from itertools import combinations

from byceps.services.tournament.engines.bracket_helpers_slots import (
    _build_single_elimination_seed_positions,
    _next_power_of_two,
)


_NOWHERE = 999


def seed_by_rank[T](ranked_lists: Sequence[Sequence[T]]) -> list[T]:
    """Return the participants of all ranked lists (one per source, best
    first) in seed order."""
    places = _sources_by_place([len(ranked) for ranked in ranked_lists])
    slots = _bracket_slot_by_seed(sum(len(sources) for sources in places))
    sources = _arrange_one_by_one(places, slots)
    _improve_by_swaps(sources, _place_ranges(places)[1:], slots)

    remaining = [iter(ranked) for ranked in ranked_lists]
    return [next(remaining[source]) for source in sources]


def _sources_by_place(lengths: list[int]) -> list[list[int]]:
    """Return, for each place, the sources that have a participant on it."""
    return [
        [source for source, length in enumerate(lengths) if length > place]
        for place in range(max(lengths, default=0))
    ]


def _place_ranges(places: list[list[int]]) -> list[range]:
    ranges = []
    start = 0
    for sources in places:
        ranges.append(range(start, start + len(sources)))
        start += len(sources)
    return ranges


def _bracket_slot_by_seed(count: int) -> list[int]:
    """Return the slot of each seed (index 0 = seed 1) in the bracket."""
    positions = _build_single_elimination_seed_positions(
        _next_power_of_two(count)
    )
    slots = [0] * len(positions)
    for slot, seed in enumerate(positions):
        slots[seed - 1] = slot
    return slots


def _meeting_round(slots: list[int], seed_a: int, seed_b: int) -> int:
    """Return the round in which the two seeds can meet at the earliest."""
    return (slots[seed_a] ^ slots[seed_b]).bit_length()


def _arrange_one_by_one(places: list[list[int]], slots: list[int]) -> list[int]:
    sources: list[int] = []
    for candidates in places:
        remaining = list(candidates)
        while remaining:
            seed = len(sources)
            best = max(
                remaining, key=partial(_earliest_meeting, sources, slots, seed)
            )
            remaining.remove(best)
            sources.append(best)
    return sources


def _earliest_meeting(
    sources: list[int], slots: list[int], seed: int, source: int
) -> int:
    return min(
        (
            _meeting_round(slots, seed, other)
            for other, other_source in enumerate(sources)
            if other_source == source
        ),
        default=_NOWHERE,
    )


def _improve_by_swaps(
    sources: list[int], ranges: list[range], slots: list[int]
) -> None:
    """Swap two seeds of the same place while that lets participants of
    the same source meet later (an early meeting weighs more than any
    number of later ones)."""
    rounds = len(slots).bit_length()
    improved = True
    while improved:
        improved = False
        for seed_range in ranges:
            for seed_a, seed_b in combinations(seed_range, 2):
                if _gain_of_swap(sources, slots, rounds, seed_a, seed_b) > 0:
                    sources[seed_a], sources[seed_b] = (
                        sources[seed_b],
                        sources[seed_a],
                    )
                    improved = True


def _gain_of_swap(
    sources: list[int], slots: list[int], rounds: int, seed_a: int, seed_b: int
) -> int:
    source_a = sources[seed_a]
    source_b = sources[seed_b]
    if source_a == source_b:
        return 0

    def cost(seed: int, source: int) -> int:
        return sum(
            4 ** (rounds - _meeting_round(slots, seed, other))
            for other, other_source in enumerate(sources)
            if other_source == source and other not in (seed_a, seed_b)
        )

    before = cost(seed_a, source_a) + cost(seed_b, source_b)
    after = cost(seed_a, source_b) + cost(seed_b, source_a)
    return before - after
