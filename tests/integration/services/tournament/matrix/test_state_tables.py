"""
The target tables of the state × action matrix are complete and use
the vocabulary of `state_targets.py`; no cell is still open for decision.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .state_targets import (
    ALLOWED,
    COLUMNS,
    FORBIDDEN,
    TABLES,
    UNREACHABLE,
    load_rows,
)


@pytest.mark.parametrize('table', list(TABLES))
def test_table_vocabulary(table):
    rows = load_rows(table)
    assert rows
    assert tuple(rows[0]) == COLUMNS
    assert {row['expected'] for row in rows} <= {
        ALLOWED,
        FORBIDDEN,
        UNREACHABLE,
    }
    assert {row['status'] for row in rows} <= {'fixed', 'assumption'}
    assert len({row['cell'] for row in rows}) == len(rows)
    assert all(row['cell'].startswith(TABLES[table] + '-') for row in rows)
