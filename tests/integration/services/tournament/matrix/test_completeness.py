"""
The completeness proofs N1–N18 for a
recorded run of all tournament tests.

Runs only with `-m tournament_completeness` and the evidence of a
complete run (see `completeness.py`)::

    TOURNAMENT_EVIDENCE_DIR=… TOURNAMENT_COVERAGE_JSON=… uv run pytest \
        -m tournament_completeness \
        tests/integration/services/tournament/matrix/test_completeness.py

Every proof fails with its list of gaps until the gaps are closed.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import os
from pathlib import Path

import pytest

from .completeness import evaluate
from .completeness_checks import CHECKS
from .evidence_recorder import EVIDENCE_VARIABLE


COVERAGE_VARIABLE = 'TOURNAMENT_COVERAGE_JSON'


@pytest.fixture(scope='module')
def proofs():
    directory = os.environ.get(EVIDENCE_VARIABLE)
    if not directory or not Path(directory).is_dir():
        pytest.fail(f'{EVIDENCE_VARIABLE} does not name a directory')
    coverage = os.environ.get(COVERAGE_VARIABLE)
    return {
        proof.number: proof
        for proof in evaluate(
            Path(directory), Path(coverage) if coverage else None
        )
    }


@pytest.mark.tournament_completeness
@pytest.mark.parametrize('number', [f'N{n}' for n in range(1, len(CHECKS) + 1)])
def test_proof(proofs, number):
    proof = proofs[number]

    assert proof.total is not None, f'{number} not measurable: {proof.note}'
    assert not proof.gaps, (
        f'{number} {proof.title}: {len(proof.gaps)} of {proof.total} open\n'
        + '\n'.join(proof.gaps[:100])
    )
