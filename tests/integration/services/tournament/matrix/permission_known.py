"""
Known deviations of the code from the target tables of the permission
matrix, by finding. Each rule names the cells it covers (endpoints,
roles, ID cases) and the outcome the code gives instead.

The check is strict both ways, as for the invariants
(`known_failures.py`): a deviation no rule explains fails the cell; a
rule whose cell meets its target fails, too (the finding is fixed and
the rule has to go).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pytest

from .permission_requests import matches


@dataclass(frozen=True, kw_only=True)
class KnownDeviation:
    finding: str
    summary: str
    applies: Callable[[dict], bool]  # which cells (route, role, case)
    actual: str  # the outcome the code gives instead

    def covers(self, row: dict) -> bool:
        return self.applies(row)


# No deviation is known. New deviations go here, by finding.
KNOWN_DEVIATIONS: list[KnownDeviation] = []


def deviation_for(row: dict) -> KnownDeviation | None:
    found = [known for known in KNOWN_DEVIATIONS if known.covers(row)]
    assert len(found) <= 1, f'{row["cell"]}: rules overlap'
    return found[0] if found else None


def assert_cell(row: dict, actual: str) -> None:
    expected = row['expected']
    known = deviation_for(row)
    if matches(row['app'], expected, actual):
        if known is not None:
            pytest.fail(
                f'{row["cell"]}: known finding no longer occurs, remove the '
                f'rule: {known.summary}'
            )
        return
    description = (
        f'{row["cell"]} {row["app"]} {row["method"]} {row["rule"]} as '
        f'{row["role"]} {row.get("case", "")}: expected {expected}, '
        f'got {actual}'
    )
    assert known is not None, description
    assert actual == known.actual, f'{description} (rule says {known.actual})'
    pytest.xfail(f'{known.finding}: {known.summary}')
