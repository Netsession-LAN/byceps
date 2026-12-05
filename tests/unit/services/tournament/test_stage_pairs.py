"""
The stage builder offers the registered pairs of preliminary and main
stage types.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import extensions, stage_pairs
from byceps.services.tournament.models import StageFamily, StageType
from byceps.services.tournament.stage_pairs import StagePair


DUEL_MAINS = [
    StageType.single_elimination,
    StageType.double_elimination,
]
FFA_MAINS = [
    StageType.ffa_single_elimination,
    StageType.ffa_flatout2_single_elimination,
]


@pytest.fixture(autouse=True)
def _core_pairs_only(monkeypatch):
    """Look at the pairs of the core, without those of extensions
    (loaded before, so that they do not add to the patched list)."""
    extensions.load_extensions()
    monkeypatch.setattr(stage_pairs, '_pairs', list(stage_pairs.CORE_PAIRS))


def test_core_main_stage_types():
    assert stage_pairs.get_main_stage_types(StageFamily.duel) == DUEL_MAINS
    assert stage_pairs.get_main_stage_types(StageFamily.ffa) == FFA_MAINS


@pytest.mark.parametrize('main_type', DUEL_MAINS)
@pytest.mark.parametrize(
    ('preliminary_type', 'expected'),
    [
        (None, True),
        (StageType.round_robin_groups, True),
        (StageType.swiss, True),
        (StageType.league, False),
        (StageType.single_elimination, False),
        (StageType.ffa_single_elimination, False),
    ],
)
def test_core_duel_pairs(main_type, preliminary_type, expected):
    assert (
        stage_pairs.is_stage_pair_allowed(
            StageFamily.duel, preliminary_type, main_type
        )
        == expected
    )


@pytest.mark.parametrize('main_type', FFA_MAINS)
@pytest.mark.parametrize(
    ('preliminary_type', 'expected'),
    [
        (None, True),
        (StageType.ffa_single_elimination, True),
        (StageType.ffa_flatout2_single_elimination, True),
        (StageType.ffa_simple, False),
        (StageType.swiss, False),
    ],
)
def test_core_ffa_pairs(main_type, preliminary_type, expected):
    assert (
        stage_pairs.is_stage_pair_allowed(
            StageFamily.ffa, preliminary_type, main_type
        )
        == expected
    )


def test_core_preliminary_stage_types():
    assert stage_pairs.get_preliminary_stage_types(StageFamily.duel) == [
        StageType.round_robin_groups,
        StageType.swiss,
    ]
    assert stage_pairs.get_preliminary_stage_types(StageFamily.ffa) == [
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    ]


def test_extension_can_add_a_pair():
    pair = StagePair(
        family=StageFamily.duel,
        preliminary_type=StageType.single_elimination,
        main_type=StageType.single_elimination,
    )

    stage_pairs.register_stage_pair(pair)
    stage_pairs.register_stage_pair(pair)

    assert stage_pairs.is_stage_pair_allowed(
        StageFamily.duel,
        StageType.single_elimination,
        StageType.single_elimination,
    )
    assert stage_pairs._pairs.count(pair) == 1
    assert stage_pairs.get_preliminary_stage_types(StageFamily.duel) == [
        StageType.round_robin_groups,
        StageType.swiss,
        StageType.single_elimination,
    ]
