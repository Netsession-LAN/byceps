"""
Who wins a match played without incident: the result pattern of a
lifecycle (crossing, subspace T4).

- `first`: the participant in the first slot wins (layers A–C).
- `favorite`: the better seed wins (the entrant registered earlier).
- `underdog`: the worse seed wins.
-   `random1`–`random3`: a fixed random order per match, from a
    generator seeded with the pattern and the match's place in the
    stage, so every run plays the same results.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import random

from .world import World


FIRST = 'first'
FAVORITE = 'favorite'
UNDERDOG = 'underdog'
RANDOM_PATTERNS = ('random1', 'random2', 'random3')
PATTERNS = (FAVORITE, UNDERDOG, *RANDOM_PATTERNS)


def finishing_order(world: World, match, stage, slots: list) -> list:
    """The occupied slots in the order the match ends, winner first."""
    pattern = world.case.switches.pattern
    if pattern == FIRST or len(slots) < 2:
        return list(slots)
    seeds = {
        entrant.participant_id: index
        for index, entrant in enumerate(world.entrants)
    }

    def seed(slot) -> int:
        return seeds.get(slot.participant_id, len(seeds))

    by_seed = sorted(slots, key=seed)
    if pattern == FAVORITE:
        return by_seed
    if pattern == UNDERDOG:
        return list(reversed(by_seed))
    generator = random.Random(  # noqa: S311
        f'{pattern}-{stage.order_no}-{match.round_no}-{match.match_no}'
    )
    generator.shuffle(by_seed)
    return by_seed
