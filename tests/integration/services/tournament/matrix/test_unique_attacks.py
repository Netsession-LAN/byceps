"""
Completeness proof N12: every uniqueness rule of the tournament tables
attacked by two actions at the same time, each in its own transaction
(`concurrency.py`, attacks in `unique_attacks.py`).

Target: the outcome equals the one of the same two actions one
after the other – the same results (accepted or refused) and the same
number of rows holding the key; no exception escapes (a server error
on a page); the refused action is refused cleanly.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .concurrency import run_one, run_together
from .evidence_recorder import record_unique_attack
from .inventory import load_target
from .proof_findings import CONCURRENCY_FINDINGS
from .proof_known import assert_proof
from .unique_attacks import OBJECT_ATTACKS
from .unique_attacks_logos import LOGO_ATTACKS


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ATTACKS = {**OBJECT_ATTACKS, **LOGO_ATTACKS}


def _rules() -> list[str]:
    return sorted(
        f'{table}: {rule}'
        for table, data in load_target()['tables'].items()
        for rule in data['unique']
    )


def test_every_unique_rule_has_an_attack():
    assert sorted(ATTACKS) == _rules()


@pytest.mark.parametrize('rule', sorted(ATTACKS))
def test_unique_rule_attacked(permission_env, monkeypatch, rule):
    env = permission_env
    app = env.apps['admin']

    serial = ATTACKS[rule](env, monkeypatch)
    one_after_other = [run_one(app, action) for action in serial.actions]
    serial_kinds = sorted(outcome.kind for outcome in one_after_other)
    serial_count = serial.count()

    attack = ATTACKS[rule](env, monkeypatch)
    run = run_together(app, attack.actions)
    record_unique_attack(rule)

    violations = [
        f'one after the other: server error {outcome.error.split(":")[0]}'
        for outcome in one_after_other
        if outcome.error is not None
    ]
    violations += [
        f'server error {outcome.error}'
        for outcome in run.outcomes
        if outcome.error is not None
    ]
    if run.kinds() != serial_kinds:
        violations.append(
            f'outcomes {run.kinds()}, one after the other {serial_kinds}'
        )
    count = attack.count()
    if count != serial_count:
        violations.append(
            f'{count} rows hold the key, one after the other {serial_count}'
        )
    assert_proof(f'unique.{rule}', violations, CONCURRENCY_FINDINGS)
