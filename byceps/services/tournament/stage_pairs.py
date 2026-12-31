"""
byceps.services.tournament.stage_pairs
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which stage may take its participants from which: one table for the
stage templates, the stage form and the stage service.

A pair names the type of the source stages (the preliminary round) and
the type of the stage that takes the best of them (the main stage). A
main stage without a preliminary is a pair, too (`preliminary_type` is
`None`): these types may be the only stage of a tournament.

Pairs marked `by_hand_only` are not used by any template; an admin may
link such stages by hand.

The core registers its pairs; extensions can add more (e.g. for a stage
type of their own).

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
    by_hand_only: bool = False


_pairs: list[StagePair] = []


def register_stage_pair(pair: StagePair) -> None:
    if pair not in _pairs:
        _pairs.append(pair)


def get_stage_pairs(family: StageFamily) -> list[StagePair]:
    """Return the pairs of the family, in registration order."""
    load_extensions()
    return [pair for pair in _pairs if pair.family == family]


def get_main_stage_types(family: StageFamily) -> list[StageType]:
    """Return the types the stage builder may put after a preliminary
    round, in registration order."""
    types: list[StageType] = []
    for pair in get_stage_pairs(family):
        if (
            pair.preliminary_type is not None
            and not pair.by_hand_only
            and pair.main_type not in types
        ):
            types.append(pair.main_type)
    return types


def get_preliminary_stage_types(family: StageFamily) -> list[StageType]:
    """Return the preliminary stage types of the family, in registration
    order."""
    types: list[StageType] = []
    for pair in get_stage_pairs(family):
        if (
            pair.preliminary_type is not None
            and not pair.by_hand_only
            and pair.preliminary_type not in types
        ):
            types.append(pair.preliminary_type)
    return types


def is_stage_pair_allowed(
    family: StageFamily,
    preliminary_type: StageType | None,
    main_type: StageType,
    *,
    by_hand: bool = False,
) -> bool:
    """Return whether the pair is allowed – by hand, also the pairs no
    template uses."""
    return any(
        pair.preliminary_type == preliminary_type
        and pair.main_type == main_type
        and (by_hand or not pair.by_hand_only)
        for pair in get_stage_pairs(family)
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
    StageFamily.duel, [None], [StageType.league, StageType.swiss]
)
register_stage_pair(
    StagePair(
        family=StageFamily.duel,
        preliminary_type=StageType.round_robin_groups,
        main_type=StageType.league,
        by_hand_only=True,
    )
)
for _ffa_type in (
    StageType.ffa_single_elimination,
    StageType.ffa_flatout2_single_elimination,
):
    _register_core_pairs(StageFamily.ffa, [None, _ffa_type], [_ffa_type])
_register_core_pairs(StageFamily.ffa, [None], [StageType.ffa_simple])
register_stage_pair(
    StagePair(
        family=StageFamily.ffa,
        preliminary_type=StageType.ffa_single_elimination,
        main_type=StageType.ffa_simple,
        by_hand_only=True,
    )
)

# The pairs of the core, before any extension adds its own.
CORE_PAIRS = tuple(_pairs)
