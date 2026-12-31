"""
The table of the pairs of stage types: which stage may take its
participants from which, and which types may be the only stage.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from itertools import product

import pytest

from byceps.services.tournament import extensions, stage_pairs
from byceps.services.tournament.models import StageFamily, StageType
from byceps.services.tournament.stage_pairs import StagePair


SE = StageType.single_elimination
DE = StageType.double_elimination
GROUPS = StageType.round_robin_groups
LEAGUE = StageType.league
SWISS = StageType.swiss
FFA_SIMPLE = StageType.ffa_simple
FFA_SE = StageType.ffa_single_elimination
FLATOUT2 = StageType.ffa_flatout2_single_elimination

DUEL_TYPES = [SE, DE, GROUPS, LEAGUE, SWISS]
FFA_TYPES = [FFA_SIMPLE, FFA_SE, FLATOUT2]

# (source type, stage type) -> template pair (`True`) or by hand only
# (`False`); every other pair is refused.
EXPECTED_DUEL_PAIRS = {
    (GROUPS, SE): True,
    (GROUPS, DE): True,
    (SWISS, SE): True,
    (SWISS, DE): True,
    (GROUPS, LEAGUE): False,
}
EXPECTED_FFA_PAIRS = {
    (FFA_SE, FFA_SE): True,
    (FLATOUT2, FLATOUT2): True,
    (FFA_SE, FFA_SIMPLE): False,
}
EXPECTED_SINGLE_STAGE_TYPES = {
    StageFamily.duel: {SE, DE, LEAGUE, SWISS},
    StageFamily.ffa: {FFA_SIMPLE, FFA_SE, FLATOUT2},
}


@pytest.fixture(autouse=True)
def _core_pairs_only(monkeypatch):
    """Look at the pairs of the core, without those of extensions
    (loaded before, so that they do not add to the patched list)."""
    extensions.load_extensions()
    monkeypatch.setattr(stage_pairs, '_pairs', list(stage_pairs.CORE_PAIRS))


@pytest.mark.parametrize(
    ('family', 'types', 'expected_pairs'),
    [
        (StageFamily.duel, DUEL_TYPES, EXPECTED_DUEL_PAIRS),
        (StageFamily.ffa, FFA_TYPES, EXPECTED_FFA_PAIRS),
    ],
)
def test_pairs_of_the_core(family, types, expected_pairs):
    for source_type, stage_type in product(types, types):
        expected = expected_pairs.get((source_type, stage_type))
        by_hand = stage_pairs.is_stage_pair_allowed(
            family, source_type, stage_type, by_hand=True
        )
        for_templates = stage_pairs.is_stage_pair_allowed(
            family, source_type, stage_type
        )

        assert by_hand == (expected is not None), (source_type, stage_type)
        assert for_templates == bool(expected), (source_type, stage_type)


@pytest.mark.parametrize('family', [StageFamily.duel, StageFamily.ffa])
def test_single_stage_types_of_the_core(family):
    types = DUEL_TYPES if family == StageFamily.duel else FFA_TYPES

    single = {
        stage_type
        for stage_type in types
        if stage_pairs.is_stage_pair_allowed(family, None, stage_type)
    }

    assert single == EXPECTED_SINGLE_STAGE_TYPES[family]


def test_no_pair_across_families():
    for source_type, stage_type in product(DUEL_TYPES, FFA_TYPES):
        assert not stage_pairs.is_stage_pair_allowed(
            StageFamily.ffa, source_type, stage_type, by_hand=True
        )
        assert not stage_pairs.is_stage_pair_allowed(
            StageFamily.duel, stage_type, source_type, by_hand=True
        )


def test_stage_builder_types_of_the_core():
    assert stage_pairs.get_main_stage_types(StageFamily.duel) == [SE, DE]
    assert stage_pairs.get_main_stage_types(StageFamily.ffa) == [
        FFA_SE,
        FLATOUT2,
    ]
    assert stage_pairs.get_preliminary_stage_types(StageFamily.duel) == [
        GROUPS,
        SWISS,
    ]
    assert stage_pairs.get_preliminary_stage_types(StageFamily.ffa) == [
        FFA_SE,
        FLATOUT2,
    ]


def test_extension_can_add_a_pair():
    pair = StagePair(family=StageFamily.duel, preliminary_type=SE, main_type=SE)

    stage_pairs.register_stage_pair(pair)
    stage_pairs.register_stage_pair(pair)

    assert stage_pairs.is_stage_pair_allowed(StageFamily.duel, SE, SE)
    assert stage_pairs._pairs.count(pair) == 1
    assert stage_pairs.get_preliminary_stage_types(StageFamily.duel) == [
        GROUPS,
        SWISS,
        SE,
    ]


def test_extension_can_add_a_pair_by_hand_only():
    pair = StagePair(
        family=StageFamily.duel,
        preliminary_type=SE,
        main_type=DE,
        by_hand_only=True,
    )

    stage_pairs.register_stage_pair(pair)

    assert stage_pairs.is_stage_pair_allowed(
        StageFamily.duel, SE, DE, by_hand=True
    )
    assert not stage_pairs.is_stage_pair_allowed(StageFamily.duel, SE, DE)
    assert SE not in stage_pairs.get_preliminary_stage_types(StageFamily.duel)
