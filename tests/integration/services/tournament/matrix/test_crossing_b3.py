"""
Crossing, separation check B3: the full cross product of the table values
as lifecycles (see `crossing_b3.py`). Not part of any regular run: it
needs `-m tournament_cross_check` and takes days.

`-k B3-sample` runs only the measured sample for the estimate of the
duration.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .crossing_b3 import b3_groups, b3_sample, b3_slice
from .crossing_book import is_resumed_and_done, write_entry
from .crossing_judge import judge_record
from .fingerprint import normalized_state
from .invariants import INVARIANTS
from .lifecycle import run_lifecycle


def _judge(env, cross_case) -> list[str]:
    record = run_lifecycle(cross_case.case, env)
    violations = {name: check(record) for name, check in INVARIANTS.items()}
    outcome, problems, _ = judge_record(record, violations)
    write_entry(cross_case.id, outcome, normalized_state(record))
    return [f'{cross_case.id} [{cross_case.case.id}]: {p}' for p in problems]


def pytest_generate_tests(metafunc):
    """Enumerating the cases takes a while: only when the run asks for
    them."""
    wanted = 'tournament_cross_check' in (metafunc.config.option.markexpr or '')
    if 'cross_case' in metafunc.fixturenames:
        metafunc.parametrize(
            'cross_case',
            b3_sample() if wanted else [],
            ids=lambda c: f'B3-sample-{c.number:07d}',
        )
    if 'bounds' in metafunc.fixturenames:
        metafunc.parametrize(
            'bounds',
            b3_groups() if wanted else [],
            ids=lambda b: f'B3-{b[0]:07d}',
        )


@pytest.mark.tournament_cross_check
def test_b3_sample(matrix_env, fast_users, cross_case):
    problems = _judge(matrix_env, cross_case)
    assert not problems, '\n'.join(problems)


@pytest.mark.tournament_cross_check
def test_b3_cross_check(matrix_env, fast_users, bounds):
    problems = []
    for cross_case in b3_slice(*bounds):
        if not is_resumed_and_done(cross_case.id):
            problems += _judge(matrix_env, cross_case)
    assert not problems, '\n'.join(problems[:30])
