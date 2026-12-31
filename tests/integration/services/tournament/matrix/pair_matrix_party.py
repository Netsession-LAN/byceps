"""
The party actions of the pair matrix: the requests of the party
table of the state tables (`state_recipes_party.py`), sent in the party of the
site by its admin, with the objects one world made there.

Moving a category: the party of the site holds the categories of
earlier worlds, so the world adds two categories to its own one and
moves the middle of these three (the variant "middle position"); both
moves of a pair use the same three.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable

from byceps.services.tournament import tournament_category_service
from byceps.util.result import Err, Ok

from tests.helpers import http_client

from .permission_requests import Call, build_url, perform
from .state_recipes_party import (
    PartyAction,
    PartyContext,
    action_for,
    party_context,
)
from .state_recipes_situation import shown_errors
from .state_requests import flashed_errors


MOVES = {
    'admin.category_move_up': 'up',
    'admin.category_move_down': 'down',
}


class ServerError(Exception):
    """A response with a 5xx status."""


def verdict(status: int, errors: list[str]):
    if status >= 500:
        raise ServerError(f'status {status}')
    if status >= 400 or errors:
        return Err('; '.join(errors) or f'status {status}')
    return Ok(status)


def world_party_context(env) -> PartyContext:
    return party_context(env, env.site_party)


def party_call_for(
    env, context: PartyContext, name: str, variant: str
) -> Callable:
    if name in MOVES:
        action = _category_move(context, MOVES[name])
    else:
        action = action_for(context, {'action': name, 'variant': variant})
    return lambda: _send(env, action)


def _send(env, action: PartyAction):
    admin = env.cast.admin
    with http_client(env.apps['admin'], user_id=admin.id) as client:
        for step in action.prepare:
            perform(client, step)
            flashed_errors(client)
        response = perform(client, action.call)
        errors = flashed_errors(client) + shown_errors(action.call, response)
    if action.refusal is not None:
        errors += action.refusal(response)
    return verdict(response.status_code, errors)


def _category_move(context: PartyContext, direction: str) -> PartyAction:
    trio = context.objects.get('category_trio')
    if trio is None:
        trio = context.objects['category_trio'] = _category_trio(context)
    url = build_url(
        'admin',
        f'/tournaments/categories/<uuid:category_id>/{direction}',
        {'category_id': trio[1]},
    )
    return PartyAction(call=Call(method='POST', url=url))


def _category_trio(context: PartyContext) -> list:
    """The world's category and two more, in their order."""
    party_id = context.party.id
    own = {context.objects['category_id']}
    for number in (2, 3):
        category = tournament_category_service.create_tournament_category(
            party_id, f'Category {number} {context.token}'
        ).unwrap()
        own.add(category.id)
    service = tournament_category_service
    categories = service.get_tournament_categories_for_party(party_id)
    return [category.id for category in categories if category.id in own]
