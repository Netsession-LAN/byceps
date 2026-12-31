"""
Recipes of the table "tournament situation × action" (state tables): for
every action and variant, what to prepare in the situation, which
request (or service call) to send, and which effect an allowed action
must have.

A cell builds both tournaments of `state_world.py` in its situation.
A recipe may prepare more (a stage, matches, a result, times written
directly); with `before_end` it prepares the playing tournament and
only then cancels or closes it, for the states that cannot be reached
afterwards (a result in a canceled tournament).

The request is observed like `state_requests.observe_request` does,
and in addition a refusal the page shows itself (an error notification
or a form error of a page rendered again after a POST) counts as an
error message: several admin forms show their errors that way.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import html
import re
from typing import Any

from byceps.database import db
from byceps.services.tournament import tournament_lifecycle_service

from tests.helpers import http_client

from .permission_requests import BASE_URLS, Call, perform, snapshot
from .state_requests import Observation, flashed_errors
from .state_world import (
    DRAFT_SITUATIONS,
    build_situation,
    complete_all_matches,
)


END_STATES = frozenset({'canceled', 'closed'})
PLAYING_STATE = 'live_playing'

_FORM_ERRORS = re.compile(r'<ol class="form-errors">(.*?)</ol>', re.S)
_FORM_ERROR_TEXT = re.compile(r'<span>(.*?)</span>', re.S)
_DANGER = re.compile(
    r'class="notification color-danger[^"]*">.*?'
    r'<div class="block-with-icon-body">\s*(.*?)\s*</div>',
    re.S,
)


@dataclass
class Context:
    """A cell: the world in its situation, and what the preparation
    made (stages, matches, prizes … by name)."""

    env: Any
    state: str
    base: str  # the situation the world was built in
    world: Any
    made: dict[str, Any] = field(default_factory=dict)
    extra_tournament_ids: set = field(default_factory=set)

    @property
    def admin(self):
        return self.env.cast.admin

    @property
    def roles(self) -> dict:
        return self.env.cast.roles

    @property
    def players(self) -> dict:
        return self.env.cast.players

    @property
    def party(self):
        return self.world.party

    @property
    def is_draft(self) -> bool:
        return self.base in DRAFT_SITUATIONS

    @property
    def tournament_ids(self) -> set:
        return self.world.tournament_ids | self.extra_tournament_ids


@dataclass(frozen=True, kw_only=True)
class Probe:
    """A request of a user, and the effect an allowed action must have
    (a check on the cell and the response)."""

    app: str
    user: Any
    call: Call
    effect: Callable[[Context, Any], bool] | None = None
    session: dict | None = None  # values put into the session first


@dataclass(frozen=True, kw_only=True)
class Recipe:
    act: Callable[[Context], Probe | Observation]
    prepare: Callable[[Context], None] | None = None
    before_end: bool = False


# --- the cell ---------------------------------------------------------------


def observe_cell(env, row: dict, recipes: dict) -> Observation:
    recipe = recipes[(row['action'], row['variant'])]
    ctx = build_context(env, row['state'], recipe)
    result = recipe.act(ctx)
    if isinstance(result, Probe):
        return observe_probe(ctx, result)
    return result


def build_context(env, state: str, recipe: Recipe) -> Context:
    end = state in END_STATES and recipe.before_end
    base = PLAYING_STATE if end else state
    world = build_situation(env.site_party, env.cast, base)
    ctx = Context(env=env, state=state, base=base, world=world)
    if recipe.prepare is not None:
        recipe.prepare(ctx)
    if end:
        _finish(ctx, state)
    db.session.expire_all()
    return ctx


def _finish(ctx: Context, state: str) -> None:
    party = ctx.party
    for tournament in (ctx.world.solo, ctx.world.team):
        if state == 'closed':
            complete_all_matches(party, tournament, ctx.admin)
            tournament_lifecycle_service.close_tournament(
                party.id, tournament.id, ctx.admin
            ).unwrap()
        else:
            tournament_lifecycle_service.cancel_tournament(
                party.id, tournament.id, ctx.admin
            ).unwrap()


def observe_probe(ctx: Context, probe: Probe) -> Observation:
    ids = (ctx.tournament_ids, ctx.world.party_ids)
    before = snapshot(*ids)
    user_id = probe.user.id if probe.user is not None else None
    with http_client(ctx.env.apps[probe.app], user_id=user_id) as client:
        if probe.session:
            with client.session_transaction() as session:
                session.update(probe.session)
        response = perform(client, probe.call)
        errors = flashed_errors(client) + shown_errors(probe.call, response)
    db.session.expire_all()
    effect = probe.effect
    return Observation(
        status=response.status_code,
        errors=errors,
        changed=snapshot(*ids) != before,
        effect=None if effect is None else bool(effect(ctx, response)),
    )


def shown_errors(call: Call, response) -> list[str]:
    """Error messages a page rendered again after a POST shows."""
    if call.method != 'POST' or response.status_code != 200:
        return []
    body = response.get_data(as_text=True)
    texts = [
        text
        for block in _FORM_ERRORS.findall(body)
        for text in _FORM_ERROR_TEXT.findall(block)
    ]
    texts.extend(_DANGER.findall(body))
    return [
        html.unescape(re.sub(r'<[^>]+>', '', text)).strip() for text in texts
    ]


# --- addresses ----------------------------------------------------------------


def admin_url(ctx: Context, tournament, suffix: str = '') -> str:
    return (
        f'{BASE_URLS["admin"]}/tournaments/for_party/{ctx.party.id}'
        f'/tournaments/{tournament.id}{suffix}'
    )


def site_url(tournament, suffix: str = '') -> str:
    return f'{BASE_URLS["site"]}/tournaments/{tournament.slug}{suffix}'


def admin_post(ctx: Context, tournament, suffix: str, data=None, effect=None):
    return Probe(
        app='admin',
        user=ctx.admin,
        call=Call(
            method='POST', url=admin_url(ctx, tournament, suffix), data=data
        ),
        effect=effect,
    )


def site_post(user, tournament, suffix: str, data=None, effect=None):
    return Probe(
        app='site',
        user=user,
        call=Call(method='POST', url=site_url(tournament, suffix), data=data),
        effect=effect,
    )
