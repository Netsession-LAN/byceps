"""
Crossing, separation check B1 (interface): T1 talks to the later
subspaces only through the stored state.

1.  Pairs of T1 cases that differ in one dimension only run one after
    the other; the fields of their end states that differ are mapped to
    the columns they come from. Every such column has to be in the fixed
    list `INTERFACE` (otherwise T1 writes something the separation does
    not know).
2.  For every column of the list, the source tree says which functions
    of the tournament system read it (attribute or key of that name),
    and the coverage of a run of T2b, T3 and T4 says which functions run
    there. A column read in a later subspace must be one of its
    dimensions (`INTERFACE[column]` names the subspace and the values);
    a column with no later dimension must not be read there.
3.  For the columns that became a later dimension because part 2 found
    them read there (registration deadline and roster lock, report of
    2026-12-22), a pair of T4 lifecycles that differs only in them ends
    in the same normalized state (`deadline_pairs`).

Part 2 needs the coverage of the later subspaces::

    coverage run --source=byceps.services.tournament -m pytest \
        -m tournament_crossing -k "T2b or T3 or T4" ...
    coverage json -o later.json
    python -m tests.integration.services.tournament.matrix.crossing_b1 later.json

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from collections import defaultdict
from functools import cache
import json
from pathlib import Path
import sys

from .crossing import CrossCase, subspace_cases


TEAM_MEMBER_ROLE = 'tournament_team_members.role'
T4_COIN_BLOCK = 'T4 coin block'
ROOT = Path(__file__).resolve().parents[5]
PACKAGE = ROOT / 'byceps' / 'services' / 'tournament'

# Column the end state of T1 can differ in → the dimension of a later
# subspace that varies it (None: no later subspace varies it).
INTERFACE: dict[str, str | None] = {
    'tournaments.status': 'every subspace (lifecycle)',
    'tournaments.team_size': 'layers A–C entry (sizes 1, 2, 5); T4 coin block',
    'tournaments.substitute_count': 'layers A–C entry (0, 1)',
    'tournaments.participant_limit': 'T2b, T4 (limit fitting the field)',
    'tournaments.coin_cost': T4_COIN_BLOCK,
    'tournaments.coin_charge_mode': T4_COIN_BLOCK,
    'tournaments.coin_refund_policy': 'T4 coin block × ways of leaving',
    'tournaments.registration_deadline': 'T4 deadline block (passed)',
    'tournaments.roster_lock_at': 'T4 deadline block (passed)',
    'tournaments.checkin_open_at': 'T2b check-in',
    'tournaments.checkin_close_at': 'T2b check-in',
    'tournament_participants.status': 'T2b, T4 (ready, withdrawn, removed)',
    'tournament_participants.checkin_state': 'T2b check-in (missed)',
    TEAM_MEMBER_ROLE: 'layers A–C entry (substitutes)',
    'tournament_coin_ledger.amount_delta': T4_COIN_BLOCK,
    'tournament_match_slots.participant_id': 'T2b drawing',
}

# Path of a field of the T1 end state → its column.
_STATE_COLUMNS = {
    ('tournament', 'status'): 'tournaments.status',
    ('tournament', 'team_size'): 'tournaments.team_size',
    ('tournament', 'substitute_count'): 'tournaments.substitute_count',
    ('tournament', 'participant_limit'): 'tournaments.participant_limit',
    ('tournament', 'coin_cost'): 'tournaments.coin_cost',
    ('tournament', 'coin_charge_mode'): 'tournaments.coin_charge_mode',
    ('tournament', 'coin_refund_policy'): 'tournaments.coin_refund_policy',
    (
        'tournament',
        'registration_deadline',
    ): 'tournaments.registration_deadline',
    ('tournament', 'roster_lock_at'): 'tournaments.roster_lock_at',
    ('tournament', 'checkin_open_at'): 'tournaments.checkin_open_at',
    ('tournament', 'checkin_close_at'): 'tournaments.checkin_close_at',
    ('entrants', 'status'): 'tournament_participants.status',
    ('entrants', 'checkin'): 'tournament_participants.checkin_state',
    ('entrants', 'members'): TEAM_MEMBER_ROLE,
    ('entrants', 'roles'): TEAM_MEMBER_ROLE,
    ('entrants', 'coins'): 'tournament_coin_ledger.amount_delta',
    ('drawn',): 'tournament_match_slots.participant_id',
}
# Traces of the run, not stored state.
_TRACES = frozenset({'steps', 'before'})

# Functions that only copy every column (database row → model, form →
# values) read nothing in the sense of B1; templates are not looked at.
_COPYING = ('_to_model', '_to_models')
_COPYING_FILES = ('/forms/', 'tourney_tournament_fields.py', '/dbmodels/')

DIMENSIONS = (
    'mode', 'size', 'substitutes', 'coins', 'checkin', 'ticket', 'way',
)  # fmt: skip
BASES_PER_DIMENSION = 4


# --- 1. the fields a dimension of T1 changes ------------------------------


def pairs() -> list[tuple[str, CrossCase, CrossCase]]:
    """(dimension, case, neighbour) for a few cases of the entry block."""
    cases = [c for c in subspace_cases('T1') if c['block'] == 'entry']
    result = []
    for dimension in DIMENSIONS:
        by_rest = defaultdict(list)
        for case in cases:
            by_rest[_rest(case, dimension)].append(case)
        groups = [group for group in by_rest.values() if len(group) > 1]
        step = max(1, len(groups) // BASES_PER_DIMENSION)
        for group in groups[::step][:BASES_PER_DIMENSION]:
            result.append((dimension, group[0], group[1]))
    return result


def _rest(case: CrossCase, dimension: str) -> tuple:
    return tuple((k, v) for k, v in case.values if k != dimension)


def differing_columns(first: dict, second: dict) -> set[str]:
    a, b = _flat(first), _flat(second)
    paths = {path for path in a.keys() | b.keys() if a.get(path) != b.get(path)}
    return {_column(path) for path in paths if path[0] not in _TRACES}


def _flat(value, path=()) -> dict[tuple, object]:
    if isinstance(value, dict):
        flat = {}
        for key, item in value.items():
            flat |= _flat(item, (*path, str(key)))
        return flat
    return {path: json.dumps(value, sort_keys=True, default=str)}


def _column(path: tuple) -> str:
    if path[0] == 'entrants':
        return _STATE_COLUMNS.get(('entrants', path[2]), '.'.join(path))
    return _STATE_COLUMNS.get(
        path[:2], _STATE_COLUMNS.get(path[:1], '.'.join(path))
    )


# --- 2. who reads a column, and does that run later ----------------------


@cache
def functions() -> dict[str, tuple[str, int, int, frozenset[str]]]:
    """Qualified name → (file, first line, last line, names it reads)."""
    found = {}
    for path in sorted(PACKAGE.rglob('*.py')):
        relative = path.relative_to(ROOT).as_posix()
        if any(part in relative for part in _COPYING_FILES):
            continue
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                if any(node.name.endswith(end) for end in _COPYING):
                    continue
                names = frozenset(_read_names(node))
                key = f'{relative}:{node.name}:{node.lineno}'
                found[key] = (relative, node.lineno, node.end_lineno, names)
    return found


def _read_names(node) -> set[str]:
    names = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Attribute):
            names.add(child.attr)
        elif isinstance(child, ast.Constant) and isinstance(child.value, str):
            names.add(child.value)
        elif isinstance(child, ast.keyword) and child.arg:
            names.add(child.arg)
    return names


def executed_functions(coverage: dict) -> set[str]:
    lines = defaultdict(set)
    for file_name, data in coverage['files'].items():
        lines[Path(file_name).as_posix()] |= set(data['executed_lines'])
    executed = set()
    for key, (relative, first, last, _) in functions().items():
        ran = next((v for k, v in lines.items() if k.endswith(relative)), set())
        if any(first < line <= last for line in ran):
            executed.add(key)
    return executed


def readers(column: str) -> set[str]:
    name = column.split('.', 1)[1]
    return {
        key for key, (_, _, _, names) in functions().items() if name in names
    }


def interface_report(coverage: dict) -> dict:
    executed = executed_functions(coverage)
    report = {}
    for column, later in INTERFACE.items():
        read_later = sorted(readers(column) & executed)
        report[column] = {
            'later_dimension': later,
            'read_in_later_subspaces': len(read_later),
            'examples': read_later[:5],
            'violation': bool(read_later) and later is None,
        }
    return report


# --- 3. the deadline columns change nothing after the registration ------


def deadline_pairs() -> list[tuple[CrossCase, CrossCase]]:
    """(case, the same case with both deadlines passed) of the T4
    deadline block, for a few cores spread over all of them and every
    way of leaving."""
    from .crossing_t4 import t4_cases

    passed = [c for c in t4_cases() if c['block'] == 'deadlines']
    cores = list(dict.fromkeys(c['core'].id for c in passed))
    step = max(1, len(cores) // BASES_PER_DIMENSION)
    chosen = set(cores[::step][:BASES_PER_DIMENSION])
    return [
        (_without_deadlines(case), case)
        for case in passed
        if case['core'].id in chosen
    ]


def _without_deadlines(case: CrossCase) -> CrossCase:
    values = tuple(
        (name, False if name == 'deadlines_passed' else value)
        for name, value in case.values
    )
    return CrossCase(subspace=case.subspace, number=case.number, values=values)


if __name__ == '__main__':
    data = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    print(json.dumps(interface_report(data), indent=2, ensure_ascii=False))
