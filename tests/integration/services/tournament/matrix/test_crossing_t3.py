"""
Crossing, subspace T3: the match cells of the state tables with every stage type of
their family (see `crossing_t3.py`). Each case is written into the
result book.

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .crossing_book import is_resumed_and_done
from .crossing_t3 import family_of, rows_by_cell, t3_cases
from .crossing_types import family_type, run_cell
from . import test_state_match


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]


@pytest.mark.tournament_crossing
@pytest.mark.parametrize('case', t3_cases(), ids=lambda case: case.id)
def test_t3_match(request, monkeypatch, fast_users, case):
    if is_resumed_and_done(case.id):
        pytest.skip('already in the result book')
    row = rows_by_cell()[case['cell']]
    with family_type(
        monkeypatch, family_of(row), case['type'], case.get('grand_final')
    ):
        run_cell(case.id, test_state_match.test_match_action, request, row)
