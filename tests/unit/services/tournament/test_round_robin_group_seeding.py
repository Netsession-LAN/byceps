"""
Round robin groups take the seeds in snake order, so the strongest
players do not all end up in group A.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections import defaultdict
from types import SimpleNamespace
from uuid import uuid4

import pytest

from byceps.services.tournament.engines.bracket_helpers import (
    snake_groups,
)
from byceps.services.tournament.engines.registry import find_stage_engine
from byceps.services.tournament.models import (
    Stage,
    StageID,
    StageStatus,
    StageType,
    TournamentID,
)
from byceps.services.tournament.round_robin_builder import (
    build_round_robin_builder_group_stage_specs,
)


def test_snake_groups_spread_the_seeds():
    assert snake_groups(list(range(1, 9)), 2) == [[1, 4, 5, 8], [2, 3, 6, 7]]
    assert snake_groups(list(range(1, 13)), 4) == [
        [1, 8, 9],
        [2, 7, 10],
        [3, 6, 11],
        [4, 5, 12],
    ]


def test_snake_groups_keep_sizes_even():
    groups = snake_groups(list(range(1, 11)), 3)
    assert sorted(len(group) for group in groups) == [3, 3, 4]
    assert sorted(item for group in groups for item in group) == list(
        range(1, 11)
    )


def test_builder_groups_spread_the_seeds():
    participants = [SimpleNamespace(id=seed) for seed in range(1, 9)]

    specs = build_round_robin_builder_group_stage_specs(
        participants, group_count=2, qualifiers_per_group=2
    )

    assert [spec.participant_ids for spec in specs] == [
        [1, 4, 5, 8],
        [2, 3, 6, 7],
    ]


@pytest.mark.parametrize(
    ('participant_count', 'group_size', 'expected_groups'),
    [
        (9, 4, [[1, 6, 7], [2, 5, 8], [3, 4, 9]]),
        (5, 4, [[1, 4, 5], [2, 3]]),
        (3, 2, [[1, 2, 3]]),
    ],
)
def test_group_size_is_an_upper_limit(
    participant_count, group_size, expected_groups
):
    """Without a group count, the groups of a single round robin groups
    stage are dealt in snake order; no participant is left alone."""
    stage = Stage(
        id=StageID(uuid4()),
        tournament_id=TournamentID(uuid4()),
        order_no=1,
        type=StageType.round_robin_groups,
        name='Gruppen',
        settings={'group_size': group_size},
        status=StageStatus.draft,
    )
    engine = find_stage_engine(stage.type)

    specs = engine.generate(stage, list(range(1, participant_count + 1)))

    opponents = defaultdict(set)
    for spec in specs.unwrap():
        # byes have an empty slot
        pair = [slot.participant_id for slot in spec.slots]
        if None not in pair:
            first, second = pair
            opponents[first].add(second)
            opponents[second].add(first)
    groups = {
        tuple(sorted({seed} | opponents[seed]))
        for seed in range(1, participant_count + 1)
    }
    assert sorted(groups) == [tuple(group) for group in expected_groups]
