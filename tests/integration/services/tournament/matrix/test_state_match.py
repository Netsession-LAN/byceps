"""
State tables, match level: every action on a match in
every match state, report mode and type family, against the target
table `state_match_action` (`state_targets.py`).

Every cell gets a tournament of its own. A state the table calls
unreachable is written directly (`state_play_match.write_state`).

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .evidence_recorder import record_matrix_cell
from .state_known import assert_state_cell
from .state_known_match import ERROR_TEXTS, RULES
from .state_play_match import reach, write_state
from .state_recipes_match import observe_action
from .state_system_match import observe_advance
from .state_targets import UNREACHABLE, load_rows


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ROWS = load_rows('state_match_action')
SYSTEM_ACTION = 'system.advance_into_match'


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['cell'])
def test_match_action(permission_env, row):
    observation = observe(permission_env, row)
    record_matrix_cell(row['cell'])
    assert_state_cell(row, observation, RULES, ERROR_TEXTS)


def observe(env, row: dict):
    if row['action'] == SYSTEM_ACTION:
        return observe_advance(env, row)
    state, mode, family = row['state'].split('|')
    bring = write_state if row['expected'] == UNREACHABLE else reach
    world = bring(env, state, mode, family)
    return observe_action(env, row, world)
