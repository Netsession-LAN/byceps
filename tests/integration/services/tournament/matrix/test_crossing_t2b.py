"""
Crossing, subspace T2b: the drawing with a database (see
`crossing_t2b.py`). Each case is written into the result book.

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .crossing_book import is_resumed_and_done, write_entry
from .crossing_judge import conclude, judge_record
from .crossing_known_lifecycle import KNOWN_T2B_DEVIATIONS
from .crossing_t2b import drawing_violations, run_drawing, t2b_cases
from .fingerprint import normalized_state


@pytest.mark.tournament_crossing
@pytest.mark.parametrize('case', t2b_cases(), ids=lambda case: case.id)
def test_t2b_drawing(matrix_env, fast_users, case):
    if is_resumed_and_done(case.id):
        pytest.skip('already in the result book')
    record = run_drawing(case, matrix_env)
    violations = drawing_violations(record)
    outcome, problems, findings = judge_record(
        record, violations, KNOWN_T2B_DEVIATIONS
    )
    write_entry(case.id, outcome, normalized_state(record))
    conclude(case.id, problems, findings)
