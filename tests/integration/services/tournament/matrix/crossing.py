"""
The crossing: the cross product, cut into five subspaces
that talk to each other only through the stored state. Within a
subspace every value is crossed with every other (also every number,
not only the boundary values), because a single case there is small.

- T1 registration until the start (`crossing_t1.py`)
-   T2 structure: (a) the engines without a database
    (`crossing_t2a.py`), (b) the drawing with a database
    (`crossing_t2b.py`)
-   T3 match: every match state × action × actor × report mode × stage
    type × solo/team (`crossing_t3.py`)
-   T4 playing through, ranking, closing, and the pages of the site per
    format (`crossing_t4.py`)
-   T5 the targets of the state and permission tables with every stage type where a stage
    or a match takes part (`crossing_t5.py`)

Every case has a fixed number: its position in the generator's order
within its subspace (`T1-000123`). The result book (`crossing_book.py`)
records every case; the completeness proof N16 fails when one is
missing.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any

from byceps.services.tournament.models import GrandFinal, StageType


@dataclass(frozen=True, kw_only=True)
class CrossCase:
    subspace: str
    number: int
    values: tuple[tuple[str, Any], ...]

    @property
    def id(self) -> str:
        return f'{self.subspace}-{self.number:06d}'

    def __getitem__(self, name: str) -> Any:
        return dict(self.values)[name]

    def get(self, name: str, default: Any = None) -> Any:
        return dict(self.values).get(name, default)

    @property
    def label(self) -> str:
        return ','.join(
            f'{name}={_short(value)}' for name, value in self.values
        )


def grand_final_key(stage_type, grand_final) -> dict[str, str]:
    """The case value of a double grand final (an option of double
    elimination); none for every other type, so their cases stay as
    they were."""
    if (
        stage_type == StageType.double_elimination
        and grand_final == GrandFinal.double
    ):
        return {'grand_final': grand_final.value}
    return {}


def _short(value: Any) -> str:
    if hasattr(value, 'id'):
        return str(value.id)
    if hasattr(value, 'value'):
        return str(value.value)
    return str(value)


def numbered(subspace: str, rows) -> tuple[CrossCase, ...]:
    """Number the rows (dicts or tuples of pairs) in their given order."""
    return tuple(
        CrossCase(
            subspace=subspace,
            number=number,
            values=tuple(row.items()) if isinstance(row, dict) else tuple(row),
        )
        for number, row in enumerate(rows)
    )


def _generators() -> dict[str, Callable[[], tuple[CrossCase, ...]]]:
    from .crossing_t1 import t1_cases
    from .crossing_t2a import t2a_cases
    from .crossing_t2b import t2b_cases
    from .crossing_t3 import t3_cases
    from .crossing_t4 import t4_cases
    from .crossing_t5 import t5_cases

    return {
        'T1': t1_cases,
        'T2a': t2a_cases,
        'T2b': t2b_cases,
        'T3': t3_cases,
        'T4': t4_cases,
        'T5': t5_cases,
    }


def subspace_cases(subspace: str) -> tuple[CrossCase, ...]:
    return _generators()[subspace]()


@cache
def case_ids_by_subspace() -> dict[str, tuple[str, ...]]:
    return {
        subspace: tuple(case.id for case in generate())
        for subspace, generate in _generators().items()
    }


def case_counts() -> dict[str, int]:
    return {
        subspace: len(ids) for subspace, ids in case_ids_by_subspace().items()
    }


def chunks(
    cases: tuple[CrossCase, ...], size: int
) -> list[tuple[CrossCase, ...]]:
    """Consecutive runs of cases, so that one test covers many small
    cases (the number of tests stays manageable)."""
    return [cases[i : i + size] for i in range(0, len(cases), size)]
