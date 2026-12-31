"""
Test parameters: one test per case and invariant, with the markers of
its layer; and the check of one invariant against the known findings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable

import pytest

from .cases import Case
from .invariants import INVARIANTS
from .known_failures import assert_invariant_holds
from .lifecycle import get_record
from .world import Env


def case_params(cases: Iterable[Case]) -> list:
    return [
        pytest.param(
            case,
            invariant,
            id=f'{case.id}-{invariant}',
            marks=_layer_marks(case),
        )
        for case in cases
        for invariant in INVARIANTS
    ]


def _layer_marks(case: Case) -> list:
    if case.layer == 'C':
        return [pytest.mark.tournament_matrix_nightly]
    marks = [pytest.mark.tournament_matrix]
    if case.is_short:
        marks.append(pytest.mark.tournament_matrix_short)
    return marks


def check_case(case: Case, invariant: str, env: Env) -> None:
    record = get_record(case, env)
    violations = INVARIANTS[invariant](record)
    assert_invariant_holds(record, invariant, violations)
