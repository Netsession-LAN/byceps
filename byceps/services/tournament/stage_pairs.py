"""
byceps.services.tournament.stage_pairs
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which preliminary stage type the stage builder may put in front of
which main stage type.

The core registers its pairs; extensions can add more (e.g. for a stage
type of their own). A main stage without a preliminary is a pair, too
(`preliminary_type` is `None`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass

from .extensions import load_extensions
from .models import StageFamily, StageType


@dataclass(frozen=True, kw_only=True)
class StagePair:
    family: StageFamily
    preliminary_type: StageType | None
    main_type: StageType


_pairs: list[StagePair] = []


def register_stage_pair(pair: StagePair) -> None:
    if pair not in _pairs:
        _pairs.append(pair)


def get_main_stage_types(family: StageFamily) -> list[StageType]:
    """Return the main stage types of the family, in registration order."""
    load_extensions()
    types: list[StageType] = []
    for pair in _pairs:
        if pair.family == family and pair.main_type not in types:
            types.append(pair.main_type)
    return types


def get_preliminary_stage_types(family: StageFamily) -> list[StageType]:
    """Return the preliminary stage types of the family, in registration
    order."""
    load_extensions()
    types: list[StageType] = []
    for pair in _pairs:
        if (
            pair.family == family
            and pair.preliminary_type is not None
            and pair.preliminary_type not in types
        ):
            types.append(pair.preliminary_type)
    return types


def is_stage_pair_allowed(
    family: StageFamily,
    preliminary_type: StageType | None,
    main_type: StageType,
) -> bool:
    load_extensions()
    return (
        StagePair(
            family=family,
            preliminary_type=preliminary_type,
            main_type=main_type,
        )
        in _pairs
    )


def _register_core_pairs(
    family: StageFamily,
    preliminary_types: list[StageType | None],
    main_types: list[StageType],
) -> None:
    for main_type in main_types:
        for preliminary_type in preliminary_types:
            register_stage_pair(
                StagePair(
                    family=family,
                    preliminary_type=preliminary_type,
                    main_type=main_type,
                )
            )


_register_core_pairs(
    StageFamily.duel,
    [None, StageType.round_robin_groups, StageType.swiss],
    [
        StageType.single_elimination,
        StageType.double_elimination,
    ],
)
_register_core_pairs(
    StageFamily.ffa,
    [
        None,
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    ],
    [
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    ],
)

# The pairs of the core, before any extension adds its own.
CORE_PAIRS = tuple(_pairs)
