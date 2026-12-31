"""
Known violations of the invariants by the current code, by finding.

Each rule says for which lifecycles an invariant is violated (decided
from the case and from facts of the run), and which violation lines
belong to the finding. The check is strict both ways:

- a violation no rule explains fails the test;
-   a rule that applies but explains no violation fails the test, too –
    the finding is fixed, and its rule has to go.

If every violation is explained, the test ends as `xfail` with the
findings as reason. The outcome depends on facts of the run (e.g.
whether a stage got generated), so the decision is made at run time
and not with a static `xfail` mark.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import re

import pytest

from .lifecycle import Record


@dataclass(frozen=True, kw_only=True)
class KnownFailure:
    finding: str
    invariant: str
    summary: str
    applies: Callable[[Record], bool]
    pattern: str  # regular expression for the violation lines

    def explains(self, violation: str) -> bool:
        return re.search(self.pattern, violation) is not None


# --- findings -------------------------------------------------------------


# None at the moment; a new finding gets a rule here.
KNOWN_FAILURES: list[KnownFailure] = []


def known_failures_for(record: Record, invariant: str) -> list[KnownFailure]:
    return [
        known
        for known in KNOWN_FAILURES
        if known.invariant == invariant and known.applies(record)
    ]


def assert_invariant_holds(
    record: Record, invariant: str, violations: list[str]
) -> None:
    """Fail on unexplained violations and on rules that explain
    nothing; end as `xfail` if known findings explain everything."""
    known = known_failures_for(record, invariant)
    unexplained = [v for v in violations if not _explained(v, known)]
    assert not unexplained, describe(unexplained)
    stale = [k for k in known if not any(k.explains(v) for v in violations)]
    if stale:
        pytest.fail(
            'Known finding(s) no longer occur, remove the rule: '
            + '; '.join(k.summary for k in stale)
        )
    if known:
        pytest.xfail('; '.join(k.summary for k in known))


def _explained(violation: str, known: list[KnownFailure]) -> bool:
    return any(k.explains(violation) for k in known)


def describe(violations: list[str]) -> str:
    return 'Invariant violated:\n' + '\n'.join(f'- {v}' for v in violations)
