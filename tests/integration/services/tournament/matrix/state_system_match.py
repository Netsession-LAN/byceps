"""
State tables, match level: the actions that are no request – the timer that
resolves waiting reports, and a participant moving on into a match
(system) – and the record of the signals a request sends.

The timer has no error message: a run that changes nothing counts as
`forbidden` (the table's "no change").

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timedelta

from byceps.services.tournament import signals
from byceps.services.tournament.confirmation_timeout import (
    resolve_pending_confirmations,
)
from byceps.services.tournament.models import MatchState

from .permission_requests import snapshot
from .state_play_match import admin_result, complete, disqualify
from .state_requests import Observation, observe_call
from .state_world_match import MatchWorld, build_world, generate, write_match


# --- signals ---------------------------------------------------------------


@contextmanager
def recorded_signals():
    """The names of the tournament signals sent meanwhile."""
    sent: list[str] = []
    receivers = []
    for value in vars(signals).values():
        if hasattr(value, 'connect') and hasattr(value, 'name'):

            def receive(sender, _name=value.name, **kwargs):
                sent.append(_name)

            value.connect(receive, weak=False)
            receivers.append((value, receive))
    try:
        yield sent
    finally:
        for signal, receiver in receivers:
            signal.disconnect(receiver)


# --- timer -----------------------------------------------------------------


class NoChange:
    """What a timer run that changed nothing counts as: the table names
    it `forbidden` (no change)."""

    def is_err(self) -> bool:
        return True

    def unwrap_err(self) -> str:
        return 'no change'


def observe_timer(world: MatchWorld, row: dict) -> Observation:
    expired = row['variant'] == 'deadline passed'
    offset = timedelta(minutes=-1 if expired else 10)
    write_match(
        world.target_id, confirmation_deadline_at=datetime.utcnow() + offset
    )

    def run():
        ids = (world.tournament_ids, world.party_ids)
        before = snapshot(*ids)
        resolve_pending_confirmations()
        return NoChange() if snapshot(*ids) == before else None

    def effect(world):
        return world.match().state in {
            MatchState.needs_admin_review.value,
            MatchState.completed.value,
        }

    return observe_call(world, run, effect)


# --- a participant moves on into a match (system) --------------------------


def observe_advance(env, row: dict) -> Observation:
    if row['state'].startswith('needs_admin_review'):
        return _opponent_follows(env)
    if row['state'].endswith('|ko'):
        return _dropped_moves_on(env)
    return _dropped_not_paired(env)


def _dropped_moves_on(env) -> Observation:
    """A disqualified participant's semifinal is decided for them; they
    move on into the final."""
    world = build_world(env, 'ko', 'both_confirm')
    first, _, final = generate(world)
    disqualify(world, world.occupied(first.id)[0].participant_id)
    world.target_id = final.id

    def effect(world):
        match = world.match()
        return match.state == 'needs_admin_review' and bool(
            match.dispute_reason_code
        )

    return observe_call(world, lambda: admin_result(world, first.id), effect)


def _dropped_not_paired(env) -> Observation:
    """The winner of a first Swiss round match drops out; the second
    round is paired once the first is complete."""
    world = build_world(env, 'swiss', 'both_confirm')
    matches = generate(world)
    complete(world, matches[0].id)
    dropped = world.occupied(matches[0].id)[0].participant_id
    disqualify(world, dropped)
    world.target_id = next(m.id for m in matches if m.round_no == 2)

    def effect(world):
        return all(
            slot.participant_id != dropped
            for match in world.matches()
            if match.round_no == 2
            for slot in world.slots(match.id)
        )

    return observe_call(
        world, lambda: admin_result(world, matches[1].id), effect
    )


def _opponent_follows(env) -> Observation:
    """The final waits in review for a disqualified finalist; the
    opponent moves on into it."""
    world = build_world(env, 'ko', 'both_confirm')
    first, second, final = generate(world)
    complete(world, first.id)
    disqualify(world, world.occupied(final.id)[0].participant_id)
    world.target_id = final.id
    assert world.match().state == 'needs_admin_review'
    reason = world.match().dispute_reason_code

    def effect(world):
        match = world.match()
        return (
            match.state == 'needs_admin_review'
            and match.dispute_reason_code == reason
        )

    return observe_call(world, lambda: admin_result(world, second.id), effect)
