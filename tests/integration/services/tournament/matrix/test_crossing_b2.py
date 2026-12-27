"""
Crossing, separation check B2: every case of the sample gives the same
end state twice in a row (see `crossing_b2.py`).

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .crossing_b2 import b2_cases, b2_difference


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]


@pytest.mark.tournament_crossing
@pytest.mark.parametrize('case', b2_cases(), ids=lambda case: f'B2-{case.id}')
def test_b2_same_state_twice(request, monkeypatch, fast_users, case):
    difference = b2_difference(case, request, monkeypatch)
    assert difference is None, difference
