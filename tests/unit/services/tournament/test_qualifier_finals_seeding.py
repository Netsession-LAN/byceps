"""
The seeding by rank: all winners first, then all runners-up, and so on;
participants of the same source meet as late as possible.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from itertools import combinations, permutations, product
from math import factorial, prod
import random

import pytest

from byceps.services.tournament.qualifier_finals.seeding import (
    _bracket_slot_by_seed,
    _meeting_round,
    seed_by_rank,
)


def _ranked_lists(lengths):
    """Participant `(source, place)`, places counted from 0."""
    return [
        [(source, place) for place in range(length)]
        for source, length in enumerate(lengths)
    ]


def _earliest_rounds_of_same_source(seeded):
    """Count, per round, the pairs of the same source that can meet
    there at the earliest (index 0 = round 1)."""
    slots = _bracket_slot_by_seed(len(seeded))
    counts = [0] * len(slots).bit_length()
    for seed_a, seed_b in combinations(range(len(seeded)), 2):
        if seeded[seed_a][0] == seeded[seed_b][0]:
            counts[_meeting_round(slots, seed_a, seed_b) - 1] += 1
    return counts


def _best_possible(lengths):
    """Try every order within each place but the first (brute force)."""
    places = [
        [source for source, length in enumerate(lengths) if length > place]
        for place in range(max(lengths))
    ]
    orders = [[tuple(places[0])]] + [permutations(p) for p in places[1:]]
    return min(
        _earliest_rounds_of_same_source(
            [
                (source, place)
                for place, order in enumerate(combination)
                for source in order
            ]
        )
        for combination in product(*orders)
    )


def _random_lengths(count, rng):
    cases = []
    while len(cases) < count:
        lengths = [rng.randint(0, 4) for _ in range(rng.randint(1, 4))]
        places = [
            sum(1 for length in lengths if length > place)
            for place in range(1, max(lengths, default=0))
        ]
        if sum(lengths) >= 2 and prod(map(factorial, places)) <= 2000:
            cases.append(lengths)
    return cases


RANDOM_CASES = _random_lengths(150, random.Random(7))  # noqa: S311


@pytest.mark.parametrize('lengths', RANDOM_CASES)
def test_every_qualifier_once_by_place_and_in_order(lengths):
    seeded = seed_by_rank(_ranked_lists(lengths))

    assert sorted(seeded) == sorted(sum(_ranked_lists(lengths), []))
    assert [place for _, place in seeded] == sorted(
        place for _, place in seeded
    )
    winners = [source for source, place in seeded if place == 0]
    assert winners == sorted(winners)


@pytest.mark.parametrize('lengths', RANDOM_CASES)
def test_no_first_round_meeting_that_another_order_avoids(lengths):
    """Pairs of the same source that can meet in the first round: as few
    as any order within the places allows."""
    seeded = seed_by_rank(_ranked_lists(lengths))

    actual = _earliest_rounds_of_same_source(seeded)
    assert actual[0] == _best_possible(lengths)[0]


@pytest.mark.parametrize(
    ('source_exponent', 'place_exponent'),
    [(a, b) for a in range(4) for b in range(4) if a + b <= 7],
)
def test_same_source_meets_not_before_all_sources_met(
    source_exponent, place_exponent
):
    """2^a sources of 2^b qualifiers: no two of a source meet before
    round a + 1."""
    lengths = [2**place_exponent] * 2**source_exponent
    seeded = seed_by_rank(_ranked_lists(lengths))

    rounds = _earliest_rounds_of_same_source(seeded)
    assert sum(rounds[:source_exponent]) == 0


def test_four_sources_of_four_fill_each_quarter_with_one_of_each():
    seeded = seed_by_rank(_ranked_lists([4, 4, 4, 4]))

    slots = _bracket_slot_by_seed(16)
    quarters = [set() for _ in range(4)]
    for seed, (source, _) in enumerate(seeded):
        quarters[slots[seed] // 4].add(source)
    assert quarters == [{0, 1, 2, 3}] * 4
    assert seeded[:4] == [(0, 0), (1, 0), (2, 0), (3, 0)]


def test_one_source_keeps_its_order():
    assert seed_by_rank([['a', 'b', 'c']]) == ['a', 'b', 'c']


def test_nothing_to_seed():
    assert seed_by_rank([]) == []
    assert seed_by_rank([[], []]) == []
