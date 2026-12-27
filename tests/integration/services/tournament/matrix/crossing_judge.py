"""
Judging a lifecycle of the crossing (subspaces T2b and T4) against the
invariants and the checks of its subspace, with the known findings of
the invariants (`known_failures.py`) and of the crossing
(`crossing_known_lifecycle.py`).

Every violation line carries the name of its check; a rule explains
the lines of its check only. Strict both ways, as in the layers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import pytest

from .known_failures import KNOWN_FAILURES
from .lifecycle import Record


def judge_record(
    record: Record, violations: dict[str, list[str]], rules=()
) -> tuple[str, list[str], list[str]]:
    """Return the outcome for the result book, the problems (unexplained
    violations, rules that explain nothing) and the findings."""
    problems: list[str] = []
    findings: set[str] = set()
    for check, lines in violations.items():
        known = [
            rule
            for rule in (*KNOWN_FAILURES, *rules)
            if rule.invariant == check and rule.applies(record)
        ]
        problems += [
            f'{check}: {line}'
            for line in lines
            if not any(rule.explains(line) for rule in known)
        ]
        for rule in known:
            if any(rule.explains(line) for line in lines):
                findings.add(rule.finding)
            else:
                problems.append(
                    f'{check}: known finding {rule.finding} no longer '
                    f'occurs, remove the rule: {rule.summary}'
                )
    if problems:
        return 'violated: ' + ' | '.join(problems)[:500], problems, []
    if findings:
        return 'known: ' + ','.join(sorted(findings)), [], sorted(findings)
    return 'ok', [], []


def conclude(case_id: str, problems: list[str], findings: list[str]) -> None:
    if problems:
        pytest.fail(f'{case_id}:\n' + '\n'.join(f'- {p}' for p in problems))
    if findings:
        pytest.xfail(', '.join(findings))
