"""
What a concurrent run of two actions did differently from the closest
of the orders one after the other: the outcomes, the tables that
differ and up to two rows per table only one side has.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from collections import Counter


def difference(kinds, state, serial: dict, run) -> str:
    """The closest order and what differs from it."""
    label, (serial_kinds, serial_state) = min(
        serial.items(),
        key=lambda item: _distance(state, item[1][1]),
    )
    tables = sorted(
        name
        for name in set(state) | set(serial_state)
        if state.get(name) != serial_state.get(name)
    )
    writes = [sorted(outcome.writes) for outcome in run.outcomes]
    return (
        f'like no order; closest {label}: outcomes {kinds} vs '
        f'{serial_kinds}, tables differing {tables}; writes {writes}; '
        + '; '.join(_rows_differing(state, serial_state, tables))
    )


def _rows_differing(state: dict, other: dict, tables: list[str]) -> list:
    """Up to two rows per table that only the attack (`+`) or only
    the closest order (`-`) has (a row twice counts twice). A row that
    only changed shows as the fields that differ."""
    lines = []
    for name in tables:
        mine = Counter(_as_list(state.get(name)))
        theirs = Counter(_as_list(other.get(name)))
        plus = list((mine - theirs).elements())
        minus = list((theirs - mine).elements())
        changed = _changed_fields(plus, minus)
        if changed is not None:
            lines.append(f'{name} changed {changed}')
            continue
        for sign, rows in (('+', plus), ('-', minus)):
            lines += [f'{name} {sign}{str(row)[:240]}' for row in rows[:2]]
    return lines


def _changed_fields(plus: list, minus: list) -> str | None:
    """`{field: attack -> order}` if one row stands against one row."""
    if len(plus) != 1 or len(minus) != 1:
        return None
    try:
        mine, theirs = ast.literal_eval(plus[0]), ast.literal_eval(minus[0])
    except ValueError, SyntaxError:
        return None
    if not isinstance(mine, dict) or not isinstance(theirs, dict):
        return None
    fields = sorted(
        key
        for key in set(mine) | set(theirs)
        if mine.get(key) != theirs.get(key)
    )
    changes = ', '.join(
        f'{key}: {mine.get(key)!r} -> {theirs.get(key)!r}' for key in fields
    )
    return '{' + changes + '}'


def _as_list(value) -> list:
    if isinstance(value, dict):
        return sorted(f'{key}={inner}' for key, inner in value.items())
    return list(value or [])


def _distance(state: dict, other: dict) -> int:
    return sum(
        1
        for name in set(state) | set(other)
        if state.get(name) != other.get(name)
    )
