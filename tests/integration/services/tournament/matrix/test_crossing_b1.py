"""
Crossing, separation check B1, part 1: the columns a dimension of T1
changes are all in the interface list (see `crossing_b1.py`). Part 2
(who reads them later) runs on the coverage of the later subspaces.
Part 3: the registration deadline and the roster lock, read later,
change nothing after the registration.

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .crossing_b1 import deadline_pairs, differing_columns, INTERFACE, pairs
from .crossing_t1_driver import run_t1
from .crossing_t1_rules import read_state
from .crossing_t4 import lifecycle_case
from .fingerprint import normalized_state
from .lifecycle import run_lifecycle


@pytest.mark.tournament_crossing
@pytest.mark.parametrize(
    ('dimension', 'case', 'neighbour'),
    pairs(),
    ids=lambda value: value if isinstance(value, str) else value.id,
)
def test_b1_t1_writes_only_the_interface(
    matrix_env, fast_users, dimension, case, neighbour
):
    first = read_state(run_t1(case, matrix_env))
    second = read_state(run_t1(neighbour, matrix_env))
    unknown = differing_columns(first, second) - set(INTERFACE)
    assert not unknown, f'{dimension}: columns outside the interface: {unknown}'


@pytest.mark.tournament_crossing
@pytest.mark.parametrize(
    ('case', 'passed'), deadline_pairs(), ids=lambda value: value.label
)
def test_b1_passed_deadlines_change_nothing_later(
    matrix_env, fast_users, case, passed
):
    without = normalized_state(run_lifecycle(lifecycle_case(case), matrix_env))
    with_passed = normalized_state(
        run_lifecycle(lifecycle_case(passed), matrix_env)
    )
    assert with_passed == without
