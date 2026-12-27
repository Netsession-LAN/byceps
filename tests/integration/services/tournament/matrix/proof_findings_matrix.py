"""
The findings of the pair matrix (every action with every action,
`test_concurrent_matrix.py`), each as a narrow rule like those of
`proof_findings.py`: which pairs, which violation, where the cause is.
A cause already found by the first pairs keeps its name.

A rule explains the server errors it names (and the outcome line of
the same run), and – where it says so – a stored state like no order
one after the other; nothing else. Reproduce one with::

    uv run pytest -m tournament_matrix \\
        "tests/integration/services/tournament/matrix/test_concurrent_matrix.py::test_concurrent_matrix_pair[<pair>]"

The rules marked `intermittent` occurred in some runs, not in all (two
runs of the whole matrix and eight of the deviating pairs, each with up
to three attacks a pair): whether the second action reads
before or after the first one's commit depends on the scheduler.
A rule stays as long as its finding still occurs in at least one of
several runs.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .proof_findings_matrix_new import NEW_FINDINGS
from .proof_known import KnownProofFinding


# No finding is known. New findings go here, by finding, with
# `finding()` of `proof_findings_matrix_new.py`.
_KNOWN: tuple[KnownProofFinding, ...] = ()

MATRIX_FINDINGS: tuple[KnownProofFinding, ...] = _KNOWN + NEW_FINDINGS
