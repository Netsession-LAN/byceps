"""
State tables, table "pages × situation": every reading
page of admin, website and API in every situation of the tournament
(and, for website and API, with the tournament hidden from the site)
against its target (`state_pages_situation.csv`).

A page refuses with a 4xx status, or with a redirect carrying a notice
(any flashed message). An allowed page answers 200 and shows what the
cell names: a file; the hidden tournament missing from a list; for the
captain the team form (in a draft with the name, live only the
picture); on the draw page the reason why the stage cannot be drawn.
A redirect of the creation page without a notice is followed one
step. The first tournament
whose page is not as allowed stands for the cell.

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import html

from flask import g
import pytest

from byceps.services.tournament import tournament_queries
from byceps.services.tournament.generation_guard import (
    check_generation_allowed_for_stage,
)
from byceps.util.l10n import get_locales

from tests.helpers import http_client

from .evidence_recorder import record_matrix_cell
from .permission_requests import BASE_URLS, Call, perform
from .state_known import assert_state_cell
from .state_known_pages import ERROR_TEXTS, KNOWN_PAGE_DEVIATIONS
from .state_recipes_pages import page_of, page_world
from .state_requests import Observation
from .state_targets import load_rows
from .state_world import DRAFT_SITUATIONS


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ROWS = load_rows('state_pages_situation')
ENTRY_PAGES = frozenset({'tournament_admin.create_form'})
NOT_LISTED = 'does not appear in the list'
FILE = '200, file'
REASON = 'blocking reason as text'
CAPTAIN_EDIT = '200 for the captain'
TO_OVERVIEW = 'redirect to the overview, no error, tab not visible'


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['cell'])
def test_page_in_situation(permission_env, row):
    world = page_world(permission_env, row)
    page = page_of(permission_env, row, world)
    observations = [
        _observe(permission_env, row, page, tournament, call)
        for tournament, call in page.calls
    ]
    record_matrix_cell(row['cell'])
    assert_state_cell(
        row, _first_not_allowed(observations), KNOWN_PAGE_DEVIATIONS,
        ERROR_TEXTS,
    )  # fmt: skip


def _first_not_allowed(observations: list[Observation]) -> Observation:
    for observation in observations:
        refused = observation.status >= 400 or observation.errors
        if refused or observation.effect is False:
            return observation
    return observations[0]


def _observe(env, row: dict, page, tournament, call: Call) -> Observation:
    user_id = page.user.id if page.user is not None else None
    with http_client(env.apps[page.app], user_id=user_id) as client:
        for step in page.prepare:
            perform(client, step)
            _flashed_texts(client)
        response = perform(client, call)
        notices = _flashed_texts(client)
        if page.endpoint in ENTRY_PAGES and _is_redirect(response, notices):
            response = client.get(BASE_URLS[page.app] + response.location)
            notices = _flashed_texts(client)
        if TO_OVERVIEW in row['expectation']:
            return _observe_to_overview(
                client, page, tournament, response, notices
            )
    status = response.status_code
    body = response.get_data(as_text=True)
    return Observation(
        status=status,
        errors=notices if 300 <= status < 400 else [],
        effect=status == 200 and _shows(env, row, tournament, body),
    )


def _observe_to_overview(client, page, tournament, response, notices):
    """Redirected to the overview without a notice, and the overview
    has no preliminaries tab."""
    status = response.status_code
    if not 300 <= status < 400 or notices:
        return Observation(status=status, errors=notices, effect=False)
    overview = f'/tournaments/{tournament.slug}'
    target = client.get(BASE_URLS[page.app] + overview)
    return Observation(
        status=status,
        effect=response.location.endswith(overview)
        and f'{overview}/preliminaries' not in target.get_data(as_text=True),
    )


def _is_redirect(response, notices: list[str]) -> bool:
    return 300 <= response.status_code < 400 and not notices


def _flashed_texts(client) -> list[str]:
    with client.session_transaction() as session:
        flashes = session.pop('_flashes', [])
    return [
        message.get('text', '') if isinstance(message, dict) else str(message)
        for _, message in flashes
    ]


def _shows(env, row: dict, tournament, body: str) -> bool:
    expectation = row['expectation']
    if expectation.startswith(FILE):
        return bool(body)
    if NOT_LISTED in expectation:
        world = page_world(env, row).world
        return not any(
            str(t.id) in body or t.title in body
            for t in (world.solo, world.team)
        )
    if expectation.startswith(CAPTAIN_EDIT):
        draft = row['state'] in DRAFT_SITUATIONS
        return 'id="logo_file"' in body and ('id="name"' in body) == draft
    if REASON in expectation:
        return _shows_reason(env, tournament, body)
    return True


def _shows_reason(env, tournament, body: str) -> bool:
    """The page names why the stage cannot be drawn, if it cannot."""
    (stage, *_) = tournament_queries.get_stages_for_tournament(
        env.site_party.id, tournament.id
    )
    # A fresh context, set up as the admin app sets up a request (the
    # shared one of the module has no locales before the first request).
    app = env.apps['admin']
    with app.app_context(), app.test_request_context():
        g.locales = get_locales()
        reason = check_generation_allowed_for_stage(stage)
    return reason is None or html.escape(reason) in body
