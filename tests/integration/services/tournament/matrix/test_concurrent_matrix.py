"""
Every pair of every action at the same time: the writing routes of the
party and situation tables of the state tables, the timer task and the
`run-tournament-timers` command – each pair (and each action with
itself) in a situation both are allowed in (`pair_matrix_plan.py`).
Two runs of the timer task or the command at once are the two workers
at the same queue of this branch.

Target: the result equals one of the two orders one after the
other – the same outcome per action (accepted, refused) and the same
stored state of the world – and no server error, neither at once nor
one after the other. The timer leaves a match another action has
locked for its next run (`SKIP LOCKED`); if it found
nothing due at once, it runs once more, and then the result has to
equal one of the orders.

Per pair, the world is built anew for each order and each attack (up
to `ATTEMPTS`, until one deviates); see `test_concurrent_pairs.py`.
With `TOURNAMENT_PAIR_LOG` set to a directory, each pair writes a line
with its outcomes there (which action was refused even alone, whether
the attack ran together or a lock serialized it).

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import json
import os
from pathlib import Path

import pytest

from .concurrency import run_one, run_together
from .pair_compare import difference
from .pair_matrix_plan import (
    COMMAND,
    EXCLUSION_REASONS,
    TIMER,
    inventory_actions,
    matrix_actions,
    plan,
)
from .pair_matrix_world import build_pair_world
from .proof_findings_matrix import MATRIX_FINDINGS
from .proof_known import assert_proof


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ACTIONS = matrix_actions()
PAIRS, EXCLUSIONS = plan()
ATTEMPTS = 3
LOG_VARIABLE = 'TOURNAMENT_PAIR_LOG'
NOT_HELD = 'tournament_api_request_metrics'
TIMERS = frozenset({TIMER, COMMAND})


def test_every_pair_is_run_or_excluded_with_a_reason():
    assert set(ACTIONS) == inventory_actions()
    count = len(ACTIONS)
    every = {
        (first, second)
        for index, first in enumerate(ACTIONS)
        for second in list(ACTIONS)[index:]
    }
    planned = [(p.first, p.second) for p in PAIRS] + [
        (e.first, e.second) for e in EXCLUSIONS
    ]
    assert len(every) == count * (count + 1) // 2
    assert sorted(planned) == sorted(every)
    assert {e.reason for e in EXCLUSIONS} <= set(EXCLUSION_REASONS)


def _holds_on(table: str) -> bool:
    """The hold waits for the first write of the action itself, not
    for a write the request makes before it."""
    return table.startswith('tournament') and table != NOT_HELD


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('pair', PAIRS, ids=lambda pair: pair.id)
def test_concurrent_matrix_pair(permission_env, pair):
    env = permission_env
    same = pair.first == pair.second
    serial, violations = {}, []
    for label, order in (
        (f'{pair.first} then {pair.second}', (0, 1)),
        (f'{pair.second} then {pair.first}', (1, 0)),
    ):
        world = build_pair_world(env, pair, ACTIONS)
        outcomes = [run_one(env.apps['admin'], world.calls[i]) for i in order]
        violations += [
            f'server error one after the other ({label}): {outcome.error}'
            for outcome in outcomes
            if outcome.error is not None
        ]
        kinds = [outcome.kind for outcome in outcomes]
        if order == (1, 0):
            kinds.reverse()  # per action, in the order of the pair
        serial[label] = (sorted(kinds) if same else kinds, world.state())

    for _ in range(ATTEMPTS):
        attack, together = _attack(env, pair, serial)
        if attack:
            break
    _log(pair, serial, together, attack)
    assert_proof(f'matrix.{pair.id}', violations + attack, MATRIX_FINDINGS)


def _attack(env, pair, serial: dict) -> tuple[list[str], bool]:
    world = build_pair_world(env, pair, ACTIONS)
    run = run_together(env.apps['admin'], world.calls, holds_on=_holds_on)
    kinds = [outcome.kind for outcome in run.outcomes]
    state = world.state()
    violations = [
        f'server error {outcome.error.split(":")[0]}: {outcome.error}'
        for outcome in run.outcomes
        if outcome.error is not None
    ]
    if not _like_an_order(pair, kinds, state, serial) and not _caught_up(
        env, pair, world, kinds, serial
    ):
        if pair.first == pair.second:
            kinds.sort()
        violations.append(difference(kinds, state, serial, run))
    return violations, run.together


def _like_an_order(pair, kinds: list[str], state, serial: dict) -> bool:
    if pair.first == pair.second:
        kinds = sorted(kinds)
    return any(
        kinds == serial_kinds and state == serial_state
        for serial_kinds, serial_state in serial.values()
    )


def _caught_up(env, pair, world, kinds: list[str], serial: dict) -> bool:
    """Run a timer that found nothing due once more, as its next run
    would; then the result has to be like an order."""
    skipped = [
        index
        for index, name in enumerate((pair.first, pair.second))
        if name in TIMERS and kinds[index] == 'err'
    ]
    if not skipped:
        return False
    kinds = list(kinds)
    for index in skipped:
        kinds[index] = run_one(env.apps['admin'], world.calls[index]).kind
    return _like_an_order(pair, kinds, world.state(), serial)


def _log(pair, serial: dict, together: bool, violations: list) -> None:
    directory = os.environ.get(LOG_VARIABLE)
    if not directory:
        return
    line = {
        'pair': pair.id,
        'serial': {label: kinds for label, (kinds, _) in serial.items()},
        'together': together,
        'violations': len(violations),
    }
    path = Path(directory) / f'pairs-{os.getpid()}.jsonl'
    with path.open('a', encoding='utf-8') as log:
        log.write(json.dumps(line) + '\n')
