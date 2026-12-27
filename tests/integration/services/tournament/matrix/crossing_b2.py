"""
Crossing, separation check B2 (determinism): the same state and the same
action give the same state afterwards. Every case of a fixed sample per
subspace runs twice in a row, each time from the same seed of the
random draws; the checksums of both end states have to be equal.

The sample is the one the cross check B3 starts from
(`crossing_b3.py`): fixed numbers, spread over each subspace.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from . import determinism
from .crossing import CrossCase, subspace_cases
from .crossing_book import checksum
from .fingerprint import normalized_state
from .lifecycle import run_lifecycle


SAMPLE_PER_SUBSPACE = 12


def sample(subspace: str, size: int = SAMPLE_PER_SUBSPACE) -> list[CrossCase]:
    """Every n-th case, so that the sample spans the whole subspace."""
    cases = subspace_cases(subspace)
    step = max(1, len(cases) // size)
    return list(cases[::step][:size])


def b2_cases() -> list[CrossCase]:
    return [
        case
        for subspace in ('T1', 'T2a', 'T2b', 'T3', 'T4', 'T5')
        for case in sample(subspace)
    ]


def end_state(case: CrossCase, request, monkeypatch) -> object:
    """Run the case once from the fixed seed; return its end state."""
    determinism.reseed()
    return _RUNNERS[case.subspace](case, request, monkeypatch)


def _t1(case, request, monkeypatch):
    from .crossing_t1_driver import run_t1
    from .crossing_t1_rules import t1_violations

    run = run_t1(case, request.getfixturevalue('matrix_env'))
    return t1_violations(run)[1]


def _t2a(case, request, monkeypatch):
    from .crossing_t2a import run_case

    return run_case(case)[2]


def _t2b(case, request, monkeypatch):
    from .crossing_t2b import run_drawing

    record = run_drawing(case, request.getfixturevalue('matrix_env'))
    return normalized_state(record)


def _t3(case, request, monkeypatch):
    from . import test_state_match
    from .crossing_t3 import family_of, rows_by_cell
    from .crossing_types import cell_outcome, family_type

    row = rows_by_cell()[case['cell']]
    with monkeypatch.context() as patch:
        with family_type(patch, family_of(row), case['type']):
            outcome, reason, _ = cell_outcome(
                test_state_match.test_match_action, request, row
            )
    return [outcome, reason]


def _t4(case, request, monkeypatch):
    from .crossing_t4 import lifecycle_case

    env = request.getfixturevalue('matrix_env')
    return normalized_state(run_lifecycle(lifecycle_case(case), env))


def _t5(case, request, monkeypatch):
    from .crossing_t5 import rows_by_cell
    from .crossing_types import cell_outcome, single_elimination_replaced
    from .test_crossing_t5 import TESTS

    row = rows_by_cell()[case['cell']]
    with monkeypatch.context() as patch:
        with single_elimination_replaced(patch, case['type']):
            outcome, reason, _ = cell_outcome(
                TESTS[case['table']], request, row
            )
    return [outcome, reason]


_RUNNERS = {
    'T1': _t1,
    'T2a': _t2a,
    'T2b': _t2b,
    'T3': _t3,
    'T4': _t4,
    'T5': _t5,
}


def b2_difference(case: CrossCase, request, monkeypatch) -> str | None:
    first = checksum(end_state(case, request, monkeypatch))
    second = checksum(end_state(case, request, monkeypatch))
    if first == second:
        return None
    return f'{case.id} [{case.label}]: end states differ ({first[:12]} ≠ {second[:12]})'
