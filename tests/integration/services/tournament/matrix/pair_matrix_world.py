"""
The world of a pair of the matrix: both tournaments of the state tables in
the pair's situation (`state_world.py`), both actions prepared by
their recipes of the target tables, and each action as a call that
sends its request – or runs the timer task or the command – in a
thread of its own.

The variant of an action is the first one its table allows in the
situation. Each preparation runs once, also when both actions share
it (two actions on the same prize, the same match). Party actions work
in the party of the site, with a category, a rule template and a logo
of each kind made for the world; its coin settings are set back to
those of the start of the run before each world.

A call ends in `Ok` (accepted), `Err` (refused: a 4xx, or an error
message, flashed or shown on the page) or raises (`ServerError` for a
5xx; any exception counts as one). The timer task and the command are
refused when nothing was due.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from byceps.database import db
from byceps.services.tournament import (
    coin_service_settings,
    tournament_category_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.confirmation_timeout import (
    resolve_pending_confirmations,
)
from byceps.services.tournament.timers import get_timer_tasks, run_timer_tasks
from byceps.services.tournament.worker_loop import repeat_every
from byceps.util.result import Err, Ok

from tests.helpers import http_client

from . import determinism
from .pair_matrix_party import (
    party_call_for,
    verdict,
    world_party_context,
)
from .pair_matrix_plan import COMMAND, PARTY, TIMER, MatrixAction, Pair
from .pair_matrix_state import pair_world_state, party_baseline
from .permission_requests import perform
from .state_recipes_situation import (
    END_STATES,
    PLAYING_STATE,
    Context,
    Probe,
    Recipe,
    shown_errors,
)
from .state_recipes_situation_admin import TOURNAMENT_RECIPES
from .state_recipes_situation_answers import ANSWER_RECIPES
from .state_recipes_situation_flatout2 import FLATOUT2_RECIPES
from .state_recipes_situation_matches import MATCH_RECIPES
from .state_recipes_situation_participants import PARTICIPANT_RECIPES
from .state_recipes_situation_site import SITE_RECIPES
from .state_recipes_situation_stages import STAGE_RECIPES
from .state_requests import flashed_errors
from .state_world import build_situation, complete_all_matches


RECIPES: dict[tuple[str, str], Recipe] = {
    **TOURNAMENT_RECIPES,
    **PARTICIPANT_RECIPES,
    **STAGE_RECIPES,
    **MATCH_RECIPES,
    **FLATOUT2_RECIPES,
    **SITE_RECIPES,
    **ANSWER_RECIPES,
}
NOTHING_DUE = 'nothing due'
_COIN_BASELINE: dict[Any, dict] = {}
# pair ID → whether the second action is prepared first
_PREPARE_REVERSED: dict[str, bool] = {}


@dataclass(frozen=True, kw_only=True)
class PairWorld:
    calls: list[Callable[[], Any]]  # the first and the second action
    state: Callable[[], dict]


def user_ids(env) -> set:
    cast = env.cast
    return {
        user.id
        for user in [cast.admin, *cast.roles.values(), *cast.players.values()]
    }


def build_pair_world(env, pair: Pair, actions: dict) -> PairWorld:
    """Prepare the first action, then the second; if that leaves the
    first without what it needs (the second dropped its stage), the
    other way round – for every world of the pair alike."""
    reverse = _PREPARE_REVERSED.get(pair.id)
    if reverse is None:
        try:
            world = _build(env, pair, actions, reverse=False)
        except Exception:  # noqa: BLE001 - try the other order
            db.session.rollback()
            _PREPARE_REVERSED[pair.id] = True
        else:
            _PREPARE_REVERSED[pair.id] = False
            return world
    return _build(env, pair, actions, reverse=_PREPARE_REVERSED[pair.id])


def _build(env, pair: Pair, actions: dict, *, reverse: bool) -> PairWorld:
    determinism.reseed()
    _run_due_timers()
    party = env.site_party
    _reset_coin_settings(party.id, env.cast.admin)
    _ensure_default_category(party.id)
    users = user_ids(env)
    baseline = party_baseline(party.id, users)
    chosen = [actions[pair.first], actions[pair.second]]
    recipes = [_recipe(action, pair.situation) for action in chosen]
    prepared = [r for r in recipes if r]
    if reverse:
        prepared.reverse()
    ctx = _context(env, pair.situation, prepared)
    if any(action.kind == PARTY for action in chosen):
        ctx.made['party'] = world_party_context(env)
    calls = [
        _call(env, ctx, action, recipe, pair.situation)
        for action, recipe in zip(chosen, recipes, strict=True)
    ]
    return PairWorld(
        calls=calls,
        state=lambda: pair_world_state(party.id, baseline, users),
    )


def _recipe(action: MatrixAction, situation: str) -> Recipe | None:
    if action.kind == PARTY:
        return None
    name = TIMER if action.name == COMMAND else action.name
    return RECIPES[(name, action.variants[situation])]


def _context(env, situation: str, recipes: list[Recipe]) -> Context:
    end = situation in END_STATES and any(r.before_end for r in recipes)
    base = PLAYING_STATE if end else situation
    world = build_situation(env.site_party, env.cast, base)
    ctx = Context(env=env, state=situation, base=base, world=world)
    for prepare in dict.fromkeys(r.prepare for r in recipes if r.prepare):
        prepare(ctx)
    if end:
        _finish(ctx, situation)
    db.session.expire_all()
    return ctx


def _finish(ctx: Context, situation: str) -> None:
    for tournament in (ctx.world.solo, ctx.world.team):
        if situation == 'closed':
            complete_all_matches(ctx.party, tournament, ctx.admin)
            tournament_lifecycle_service.close_tournament(
                ctx.party.id, tournament.id, ctx.admin
            ).unwrap()
        else:
            tournament_lifecycle_service.cancel_tournament(
                ctx.party.id, tournament.id, ctx.admin
            ).unwrap()


def _call(env, ctx: Context, action: MatrixAction, recipe, situation: str):
    if action.kind == PARTY:
        variant = action.variants[situation]
        return party_call_for(env, ctx.made['party'], action.name, variant)
    if action.name == TIMER:
        return _timer
    if action.name == COMMAND:
        return _command
    probe = recipe.act(ctx)
    return lambda: _send(env, probe)


# --- the calls ----------------------------------------------------------------


def _send(env, probe: Probe):
    user_id = probe.user.id if probe.user is not None else None
    with http_client(env.apps[probe.app], user_id=user_id) as client:
        if probe.session:
            with client.session_transaction() as session:
                session.update(probe.session)
        response = perform(client, probe.call)
        errors = flashed_errors(client) + shown_errors(probe.call, response)
    return verdict(response.status_code, errors)


def _timer():
    count = resolve_pending_confirmations()
    return Ok(count) if count else Err(NOTHING_DUE)


def _command():
    """One run of `run-tournament-timers` (`--every 0`) in the app of
    the thread: its loop with the timer tasks of the core."""
    messages: list[str] = []
    repeat_every(
        0,
        lambda: messages.extend(run_timer_tasks(get_timer_tasks())),
        name='tournament_timers',
    )
    return Ok(messages) if messages else Err(NOTHING_DUE)


def _run_due_timers() -> None:
    """The timer acts on every tournament: what an earlier world left
    due is done before this one is prepared, so that the outcome of a
    timer in the pair is that of its own world."""
    run_timer_tasks(get_timer_tasks())
    db.session.commit()


# --- the party ----------------------------------------------------------------


def _ensure_default_category(party_id) -> None:
    """The first tournament of a party gives it a default category
    (once); that is not the pair's doing, so it exists before the
    baseline – also after a pair deleted it."""
    tournament_category_service.resolve_tournament_category_id_for_party(
        party_id, None
    ).unwrap()
    db.session.commit()


# --- coins of the party -------------------------------------------------------


def _reset_coin_settings(party_id, admin) -> None:
    """Set the coin settings of the party back to those it had when the
    first world was built (a party action may have changed them)."""
    if party_id not in _COIN_BASELINE:
        service = coin_service_settings
        settings = service.get_coin_settings(party_id)
        _COIN_BASELINE[party_id] = {
            'enabled': settings.enabled,
            'default_coin_amount': settings.default_coin_amount,
            'ticket_category_coin_amounts': {
                row.ticket_category_id: row.coin_amount
                for row in service.get_ticket_category_coin_settings_for_party(
                    party_id
                )
            },
        }
    coin_service_settings.configure_coin_settings(
        party_id, admin, **_COIN_BASELINE[party_id]
    ).unwrap()
