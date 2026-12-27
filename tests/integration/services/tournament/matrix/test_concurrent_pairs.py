"""
Concurrent pairs: every pair of actions of a world (and every
action twice) really at the same time, each in its own transaction –
among them the timer against the confirmation (the confirmation time
runs out while the opponent confirms).

Target: the result equals one of the two orders one after the
other – the same outcome per action (accepted or refused) and the same
stored state of the tournament – and no exception escapes.

Per pair, worlds are built the same way: one for each order, one for
each attack (up to `ATTEMPTS`, until one deviates). The recorder notes the tables each action read
and wrote; the overlap is part of a failure message.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from . import determinism
from .concurrency import run_one, run_together
from .pair_actions import pairs, WORLDS
from .pair_compare import difference
from .pair_state import normalized_state
from .proof_findings import PAIR_FINDINGS
from .proof_known import assert_proof


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

PAIRS = pairs()
# After the first write of both actions, their statements interleave as
# the scheduler lets them; a race there may need more than one attack.
ATTEMPTS = 3


def _user_ids(env) -> set:
    cast = env.cast
    return {
        user.id
        for user in [cast.admin, *cast.roles.values(), *cast.players.values()]
    }


def _serial(env, world_name: str, order: tuple[str, str]):
    app = env.apps['admin']
    world = _world(env, world_name)
    outcomes = [run_one(app, world.actions[name]) for name in order]
    return outcomes, _state(env, world)


def _world(env, world_name: str):
    """Every world of a pair draws the same random values (the order
    of the players in the bracket)."""
    determinism.reseed()
    return WORLDS[world_name](env)


def _state(env, world) -> dict:
    return {
        **normalized_state(world.tournament.id, _user_ids(env)),
        **world.extra_state(),
    }


@pytest.mark.parametrize(
    ('world_name', 'first', 'second'),
    PAIRS,
    ids=[f'{w}.{a}+{b}' for w, a, b in PAIRS],
)
def test_concurrent_pair(permission_env, world_name, first, second):
    env = permission_env
    orders = {
        f'{first} then {second}': (first, second),
        f'{second} then {first}': (second, first),
    }
    serial = {}
    for label, order in orders.items():
        outcomes, state = _serial(env, world_name, order)
        kinds = [outcome.kind for outcome in outcomes]
        if order != (first, second):
            kinds.reverse()  # per action, in the order of the pair
        serial[label] = (kinds, state)

    if first == second:  # which of the two went first is unknown
        serial = {k: (sorted(v[0]), v[1]) for k, v in serial.items()}

    for _ in range(ATTEMPTS):
        violations = _attack(env, world_name, first, second, serial)
        if violations:
            break
    assert_proof(
        f'pair.{world_name}.{first}+{second}',
        violations,
        PAIR_FINDINGS,
    )


def _attack(env, world_name, first, second, serial: dict) -> list[str]:
    world = _world(env, world_name)
    run = run_together(
        env.apps['admin'], [world.actions[first], world.actions[second]]
    )
    kinds = [outcome.kind for outcome in run.outcomes]
    if first == second:
        kinds.sort()
    state = _state(env, world)
    violations = [
        f'server error {outcome.error.split(":")[0]}'
        for outcome in run.outcomes
        if outcome.error is not None
    ]
    if not any(
        kinds == serial_kinds and state == serial_state
        for serial_kinds, serial_state in serial.values()
    ):
        violations.append(difference(kinds, state, serial, run))
    return violations
