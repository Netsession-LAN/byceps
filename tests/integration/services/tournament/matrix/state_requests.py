"""
One action of the state tables (state × action) and its outcome in the words of
the target tables.

An action is a request (`Call`) by a user, or a direct service or timer
call. Its outcome:

-   `allowed`: no error message, no 4xx/5xx, and – if the recipe names
    one – the expected effect is there;
-   `allowed without effect`: as allowed, but the expected effect is
    missing;
- `forbidden`: an error message or 4xx, nothing changed;
- `forbidden, but changed`: refused, but the stored state changed;
- `server error`: 5xx (never right).

An `unreachable` cell holds when there is no server error.

The error message is kept; `state_errors.py` names the message each
error key (`err:…`) of the tables stands for.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from tests.helpers import http_client

from .permission_requests import (
    ERROR_CATEGORY,
    Call,
    perform,
    snapshot,
)


ALLOWED = 'allowed'
ALLOWED_WITHOUT_EFFECT = 'allowed without effect'
FORBIDDEN = 'forbidden'
FORBIDDEN_BUT_CHANGED = 'forbidden, but changed'
SERVER_ERROR = 'server error'
NO_SERVER_ERROR = 'no server error'


@dataclass(frozen=True, kw_only=True)
class Observation:
    status: int
    errors: list[str] = field(default_factory=list)  # flashed error texts
    changed: bool = False
    effect: bool | None = None  # `None`: the recipe names no effect


@dataclass(frozen=True, kw_only=True)
class StateRequest:
    """A request of a user, and the effect an allowed action must have
    (a check on the world; `None` if the recipe names none)."""

    app: str
    user: object | None
    call: Call
    effect: Callable[[object], bool] | None = None


def observe_request(env, request: StateRequest, world) -> Observation:
    """Send the request as the user and observe what it did."""
    ids = (world.tournament_ids, world.party_ids)
    before = snapshot(*ids)
    user_id = request.user.id if request.user is not None else None
    with http_client(env.apps[request.app], user_id=user_id) as client:
        response = perform(client, request.call)
        errors = flashed_errors(client)
    effect = request.effect
    return Observation(
        status=response.status_code,
        errors=errors,
        changed=snapshot(*ids) != before,
        effect=None if effect is None else bool(effect(world)),
    )


def observe_call(world, action: Callable[[], object], effect=None):
    """Run a service or timer call and observe what it did. A returned
    `Err` counts as an error message."""
    ids = (world.tournament_ids, world.party_ids)
    before = snapshot(*ids)
    result = action()
    errors = []
    if hasattr(result, 'is_err') and result.is_err():
        errors = [str(result.unwrap_err())]
    return Observation(
        status=200,
        errors=errors,
        changed=snapshot(*ids) != before,
        effect=None if effect is None else bool(effect(world)),
    )


def flashed_errors(client) -> list[str]:
    with client.session_transaction() as session:
        flashes = session.pop('_flashes', [])
    return [
        message.get('text', '')
        for _, message in flashes
        if isinstance(message, dict)
        and message.get('category') == ERROR_CATEGORY
    ]


def outcome(observation: Observation) -> str:
    if observation.status >= 500:
        return SERVER_ERROR
    refused = observation.status >= 400 or bool(observation.errors)
    if refused:
        return FORBIDDEN_BUT_CHANGED if observation.changed else FORBIDDEN
    if observation.effect is False:
        return ALLOWED_WITHOUT_EFFECT
    return ALLOWED


def meets(expected: str, observation: Observation) -> bool:
    """Whether the observation meets the expected outcome of a cell
    (`allowed`, `forbidden`, `unreachable`)."""
    if expected == 'unreachable':
        return observation.status < 500
    return outcome(observation) == expected
