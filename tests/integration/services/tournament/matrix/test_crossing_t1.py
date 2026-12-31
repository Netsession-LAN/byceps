"""
Crossing, subspace T1: from the registration to the start (see
`crossing_t1.py`). One test per block of cases; each case is written
into the result book.

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .crossing_book import is_resumed_and_done, write_entry
from .crossing_known import Verdicts
from .crossing_known_entry import KNOWN_T1_DEVIATIONS
from .crossing_t1 import t1_groups
from .crossing_t1_driver import run_t1
from .crossing_t1_rules import t1_violations


@pytest.mark.tournament_crossing
@pytest.mark.parametrize('cases', t1_groups(), ids=lambda cases: cases[0].id)
def test_t1_registration(matrix_env, fast_users, cases):
    verdicts = Verdicts()
    for case in cases:
        if is_resumed_and_done(case.id):
            continue
        run = run_t1(case, matrix_env)
        violations, state = t1_violations(run)
        lines = [
            f'{check}: {line}'
            for check, check_lines in violations.items()
            for line in check_lines
        ]
        outcome = verdicts.judge(case, lines, KNOWN_T1_DEVIATIONS)
        write_entry(case.id, outcome, state)
    verdicts.conclude(KNOWN_T1_DEVIATIONS)
