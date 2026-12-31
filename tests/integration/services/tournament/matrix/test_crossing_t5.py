"""
Crossing, subspace T5: the stage, situation, participant and page cells
of the state and permission tables with every stage type (see `crossing_t5.py`). Each
case is written into the result book.

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from . import (
    test_state_pages,
    test_state_participant,
    test_state_situation,
    test_state_stage,
)
from .crossing_book import is_resumed_and_done
from .crossing_t5 import rows_by_cell, t5_cases, worlds_of_type
from .crossing_t5_premises import judge_for_type
from .crossing_types import run_cell, single_elimination_replaced


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

TESTS = {
    'state_stage_action': test_state_stage.test_stage_action,
    'state_situation_action': test_state_situation.test_situation_action,
    'state_participant_action': test_state_participant.test_participant_action,
    'state_pages_situation': test_state_pages.test_page_in_situation,
}


@pytest.mark.tournament_crossing
@pytest.mark.parametrize('case', t5_cases(), ids=lambda case: case.id)
def test_t5_cell(request, monkeypatch, fast_users, case):
    if is_resumed_and_done(case.id):
        pytest.skip('already in the result book')
    row = rows_by_cell()[case['cell']]
    env = request.getfixturevalue('permission_env')
    with (
        single_elimination_replaced(
            monkeypatch, case['type'], case.get('grand_final')
        ),
        worlds_of_type(env, case['type'], case.get('grand_final')),
    ):
        run_cell(
            case.id,
            TESTS[case['table']],
            request,
            row,
            lambda reason: judge_for_type(case['type'], reason),
        )
