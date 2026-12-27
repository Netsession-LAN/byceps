"""
State tables, table "party × action": categories, coins,
rule templates, logos and the creation form against their target
(`state_party_action.csv`), each cell in a party of its own.

A refusal is a 4xx status or an error message – flashed, or shown on
the page the action renders again; the recipe may name a redirect as
a refusal, too. An allowed action needs the effect its recipe names.

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.database import db

from tests.helpers import http_client

from .evidence_recorder import record_matrix_cell
from .permission_requests import perform, snapshot
from .state_known import assert_state_cell
from .state_known_party import ERROR_TEXTS, KNOWN_PARTY_DEVIATIONS
from .state_recipes_party import action_for, party_context
from .state_recipes_situation import shown_errors
from .state_requests import Observation, flashed_errors
from .state_targets import load_rows


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ROWS = load_rows('state_party_action')


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['cell'])
def test_party_action(permission_env, make_party, brand, row):
    context = party_context(permission_env, make_party(brand))
    action = action_for(context, row)
    observation = _observe(permission_env, context, action)
    record_matrix_cell(row['cell'])
    assert_state_cell(row, observation, KNOWN_PARTY_DEVIATIONS, ERROR_TEXTS)


def _observe(env, context, action) -> Observation:
    ids = (action.tournament_ids, {context.party.id, env.site_party.id})
    before = snapshot(*ids)
    with http_client(env.apps['admin'], user_id=env.cast.admin.id) as client:
        for step in action.prepare:
            perform(client, step)
            flashed_errors(client)
        response = perform(client, action.call)
        errors = flashed_errors(client) + shown_errors(action.call, response)
    if action.refusal is not None:
        errors += action.refusal(response)
    changed = snapshot(*ids) != before
    db.session.expire_all()
    effect = action.effect
    return Observation(
        status=response.status_code,
        errors=errors,
        changed=changed,
        effect=None if effect is None else bool(effect(response, changed)),
    )
