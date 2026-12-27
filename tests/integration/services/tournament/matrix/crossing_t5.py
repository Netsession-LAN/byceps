"""
Crossing, subspace T5: the targets of the state and permission tables where a stage takes
part – actions on stages, participants and the tournament in every
situation, and every page in every situation – with every stage type.

The worlds of these tables build a single elimination stage; T5 runs
every cell again with each of the eight other types
(`crossing_types.single_elimination_replaced`). The actions on the
party (`state_party_action`) have no stage and are not crossed.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache

from byceps.services.tournament.models import StageType

from .crossing import CrossCase, grand_final_key, numbered
from .formats import type_variants
from .state_targets import load_rows


TABLES = (
    'state_stage_action',
    'state_situation_action',
    'state_participant_action',
    'state_pages_situation',
)
OTHER_TYPES = tuple(
    variant
    for variant in type_variants(StageType)
    if variant[0] != StageType.single_elimination
)


def _rows():
    for table in TABLES:
        for row in load_rows(table):
            for stage_type, grand_final in OTHER_TYPES:
                yield {
                    'table': table,
                    'cell': row['cell'],
                    'type': stage_type,
                } | grand_final_key(stage_type, grand_final)


@cache
def t5_cases() -> tuple[CrossCase, ...]:
    return numbered('T5', _rows())


@cache
def rows_by_cell() -> dict[str, dict]:
    return {row['cell']: row for table in TABLES for row in load_rows(table)}


# The worlds the page cells share, per stage type (see `worlds_of_type`).
_WORLDS_BY_TYPE: dict[tuple[int, StageType, str | None], dict] = {}


@contextmanager
def worlds_of_type(
    env, stage_type: StageType, grand_final: str | None = None
) -> Iterator[None]:
    """The page cells of the permission tables share their worlds per situation in the
    environment of the module (`env.shared`). A world built while one
    type replaced single elimination must not serve a case of another
    type: the shared worlds are kept per type."""
    others = dict(env.shared)
    env.shared.clear()
    key = (id(env), stage_type, grand_final)
    env.shared.update(_WORLDS_BY_TYPE.get(key, {}))
    try:
        yield
    finally:
        _WORLDS_BY_TYPE[key] = dict(env.shared)
        env.shared.clear()
        env.shared.update(others)
