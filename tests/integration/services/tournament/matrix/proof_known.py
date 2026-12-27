"""
Known findings of the proof tests for form rules (N10), concurrency
(N12) and time boundaries (N14), as rules applied at run time.

Strict both ways, like `known_failures.py`: a violation no rule
explains fails the test; a rule that applies to a case but explains no
violation fails it, too (the finding is fixed, the rule has to go).
If every violation is explained, the test ends as `xfail` with the
findings as reason. The rules themselves stand in `proof_findings.py`.
A rule marked `intermittent` (a race the attack may miss) is exempt
from the second check.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
import re

import pytest


@dataclass(frozen=True, kw_only=True)
class KnownProofFinding:
    finding: str  # a short name of the finding
    summary: str
    where: str  # file:line of the cause
    applies: Callable[[str], bool]  # the case ID
    pattern: str  # regular expression for the violation lines
    # A race of concurrent actions that a run may miss: not stale if it
    # does not occur (the test then passes), still the only explanation
    # accepted for its violation.
    intermittent: bool = False

    def explains(self, violation: str) -> bool:
        return re.search(self.pattern, violation) is not None


def case_in(*case_ids: str) -> Callable[[str], bool]:
    wanted = frozenset(case_ids)
    return lambda case_id: case_id in wanted


def assert_proof(
    case_id: str,
    violations: Sequence[str],
    findings: Sequence[KnownProofFinding],
) -> None:
    known = [finding for finding in findings if finding.applies(case_id)]
    unexplained = [
        violation
        for violation in violations
        if not any(finding.explains(violation) for finding in known)
    ]
    assert not unexplained, f'{case_id}: ' + '; '.join(unexplained)
    stale = [
        finding
        for finding in known
        if not finding.intermittent
        and not any(finding.explains(violation) for violation in violations)
    ]
    if stale:
        pytest.fail(
            f'{case_id}: known finding no longer occurs, remove the rule: '
            + '; '.join(f'{f.finding} {f.summary}' for f in stale)
        )
    known = [
        finding
        for finding in known
        if any(finding.explains(violation) for violation in violations)
    ]
    if known:
        pytest.xfail(
            '; '.join(f'{f.finding}: {f.summary} ({f.where})' for f in known)
        )
