"""
The target tables of the state × action matrix – tournament situation,
stage, match, participant and party level, and every reading page in
every situation.

The expected outcome of a cell is not read from the code. The tables
were derived from the documentation (`docs/features/tournament/*.rst`)
and, where it says nothing, from decisions; the `source` of every cell
names the passage or the decision. The CSV files next to this module
are the tables themselves: change a cell there.

Expected outcomes: `allowed` (with the expected effect); `forbidden`
(with an error key `err:…`; nothing changed, no server error);
`unreachable` (the test writes the state directly; the action must not
raise a server error or damage anything).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import csv
from pathlib import Path


ALLOWED, FORBIDDEN, UNREACHABLE = 'allowed', 'forbidden', 'unreachable'
COLUMNS = (
    'cell', 'level', 'action', 'variant', 'state', 'expected',
    'expectation', 'source', 'status', 'finding', 'question',
)  # fmt: skip
HERE = Path(__file__).parent

# table name → prefix of its cells
TABLES = {
    'state_situation_action': 'situation',
    'state_stage_action': 'stage',
    'state_match_action': 'match',
    'state_match_action_planned': 'match-planned',
    'state_participant_action': 'participant',
    'state_party_action': 'party',
    'state_pages_situation': 'pages',
}
# Tables of routes not built yet; counted and run only once they are.
PLANNED_TABLES: frozenset[str] = frozenset()


def path_of(table: str) -> Path:
    return HERE / f'{table}.csv'


def load_rows(table: str) -> list[dict]:
    with path_of(table).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter=';'))


def active_tables() -> list[str]:
    return [table for table in TABLES if table not in PLANNED_TABLES]
