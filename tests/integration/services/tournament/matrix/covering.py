"""
Covering arrays for the combination matrix: every combination of `t`
values of different parameters appears in at least one row.

A small, deterministic greedy algorithm (no third-party dependency):
rows are built one after another, each one starting from the first
still uncovered combination and then choosing, parameter by parameter,
the value that completes the most uncovered combinations. Ties go to
the first value, so the result depends only on the input order.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import combinations, product
from typing import Any


Row = dict[str, Any]
# Return `False` if a (partial) assignment can never be part of a row.
Constraint = Callable[[Row], bool]
Combination = tuple[tuple[str, Any], ...]


@dataclass(frozen=True, kw_only=True)
class Parameter:
    name: str
    values: Sequence[Any]


def build_covering_rows(
    parameters: Sequence[Parameter], strength: int, is_allowed: Constraint
) -> list[Row]:
    """Return valid rows that cover every allowed `strength`-combination
    that can be part of a valid row at all."""
    order = [parameter.name for parameter in parameters]
    uncovered = dict.fromkeys(
        _collect_allowed_combinations(parameters, strength, is_allowed)
    )
    rows: list[Row] = []
    while uncovered:
        first = next(iter(uncovered))
        row = _build_row(parameters, first, uncovered, is_allowed)
        if row is None:
            # Cannot be completed to a valid row; give it up.
            del uncovered[first]
            continue
        rows.append(row)
        for combination in _combinations_of_row(row, order, strength):
            uncovered.pop(combination, None)
    return rows


def count_uncovered(
    rows: Sequence[Row],
    parameters: Sequence[Parameter],
    strength: int,
    is_allowed: Constraint,
) -> int:
    """Return how many allowed combinations no row covers."""
    order = [parameter.name for parameter in parameters]
    covered = {
        combination
        for row in rows
        for combination in _combinations_of_row(row, order, strength)
    }
    required = _collect_allowed_combinations(parameters, strength, is_allowed)
    return sum(1 for combination in required if combination not in covered)


def _collect_allowed_combinations(
    parameters: Sequence[Parameter], strength: int, is_allowed: Constraint
) -> list[Combination]:
    collected: list[Combination] = []
    for chosen in combinations(parameters, strength):
        names = [parameter.name for parameter in chosen]
        for values in product(*(parameter.values for parameter in chosen)):
            combination = tuple(zip(names, values, strict=True))
            if is_allowed(dict(combination)):
                collected.append(combination)
    return collected


def _combinations_of_row(
    row: Row, order: list[str], strength: int
) -> list[Combination]:
    names = [name for name in order if name in row]
    return [
        tuple((name, row[name]) for name in chosen)
        for chosen in combinations(names, strength)
    ]


def _build_row(
    parameters: Sequence[Parameter],
    first: Combination,
    uncovered: dict[Combination, None],
    is_allowed: Constraint,
) -> Row | None:
    order = [parameter.name for parameter in parameters]
    row: Row = dict(first)
    for parameter in parameters:
        if parameter.name in row:
            continue
        value = _best_value(parameter, row, order, uncovered, is_allowed)
        if value is _NONE:
            return None
        row[parameter.name] = value
    return row if is_allowed(row) else None


_NONE = object()


def _best_value(
    parameter: Parameter,
    row: Row,
    order: list[str],
    uncovered: dict[Combination, None],
    is_allowed: Constraint,
) -> Any:
    best_value: Any = _NONE
    best_gain = -1
    strength = len(next(iter(uncovered)))
    assigned = [name for name in order if name in row]
    for value in parameter.values:
        candidate = {**row, parameter.name: value}
        if not is_allowed(candidate):
            continue
        gain = sum(
            1
            for others in combinations(assigned, strength - 1)
            if _sorted_combination(candidate, order, parameter.name, others)
            in uncovered
        )
        if gain > best_gain:
            best_value, best_gain = value, gain
    return best_value


def _sorted_combination(
    row: Row, order: list[str], name: str, others: tuple[str, ...]
) -> Combination:
    names = sorted((name, *others), key=order.index)
    return tuple((n, row[n]) for n in names)
