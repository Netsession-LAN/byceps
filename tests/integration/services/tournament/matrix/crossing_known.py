"""
Known deviations of the code in the subspaces of the crossing, by finding,
and the judgement of one case and of a run of cases.

Strict both ways, as everywhere in the matrix: a violation no rule
explains fails; a rule that applies to a case without explaining a
violation fails, too (the finding is fixed, the rule has to go). A
test that covers many cases ends as `xfail` with the findings and the
number of cases per finding when every violation is explained.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
import re

import pytest

from .crossing import CrossCase


@dataclass(frozen=True, kw_only=True)
class KnownCrossDeviation:
    finding: str
    summary: str
    applies: Callable[[CrossCase], bool]
    pattern: str  # regular expression for the violation lines

    def explains(self, violation: str) -> bool:
        return re.search(self.pattern, violation) is not None


@dataclass(kw_only=True)
class Verdicts:
    """The judgement of a run of cases."""

    problems: list[str] = field(default_factory=list)
    findings: Counter = field(default_factory=Counter)

    def judge(
        self,
        case: CrossCase,
        violations: list[str],
        rules: Iterable[KnownCrossDeviation],
    ) -> str:
        """Judge one case; return its outcome for the result book."""
        applying = [rule for rule in rules if rule.applies(case)]
        unexplained = [
            v for v in violations if not any(r.explains(v) for r in applying)
        ]
        unused = [
            rule
            for rule in applying
            if not any(rule.explains(v) for v in violations)
        ]
        for violation in unexplained:
            self.problems.append(f'{case.id} [{case.label}]: {violation}')
        for rule in unused:
            self.problems.append(
                f'{case.id} [{case.label}]: known finding {rule.finding} no '
                f'longer occurs, remove the rule: {rule.summary}'
            )
        explained = sorted({r.finding for r in applying if r not in unused})
        for finding in explained:
            self.findings[finding] += 1
        if unexplained or unused:
            return 'violated: ' + '; '.join(
                unexplained + [r.finding for r in unused]
            )
        if explained:
            return 'known: ' + ','.join(explained)
        return 'ok'

    def conclude(self, rules: Iterable[KnownCrossDeviation]) -> None:
        """Fail with the problems, or end as `xfail` with the findings."""
        if self.problems:
            shown = '\n'.join(self.problems[:30])
            pytest.fail(f'{len(self.problems)} problems:\n{shown}')
        if self.findings:
            summaries = {rule.finding: rule.summary for rule in rules}
            pytest.xfail(
                '; '.join(
                    f'{finding} ({count} cases): {summaries.get(finding, "")}'
                    for finding, count in sorted(self.findings.items())
                )
            )
