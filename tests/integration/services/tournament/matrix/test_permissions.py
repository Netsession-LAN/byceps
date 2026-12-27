"""
The permission matrix. Every route with
every role, and every foreign or unknown ID, against the target tables
(`permission_targets.py`); a refusal must leave the stored state
unchanged.

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from tests.helpers import http_client

from .evidence_recorder import record_matrix_cell
from .permission_answers import (
    prepare_answer_situation,
    prepare_report_to_accept,
)
from .permission_calls import (
    WRONG_TOKEN,
    admin_call,
    admin_values,
    api_call,
    foreign_value,
    site_call,
    site_kind,
    site_values,
)
from .permission_known import assert_cell
from .permission_requests import (
    flash_categories,
    outcome,
    perform,
    snapshot,
)
from .permission_targets import (
    ACCOUNT_NOT_INITIALIZED,
    CHECKIN_WINDOW_OPEN,
    FOREIGN_ID_FILE,
    REFEREE_OF_OTHER_TOURNAMENT,
    ROUTE_ROLE_FILE,
    SITE_ACTIONS,
    SUSPENDED_ACCOUNT,
    VISIBLE_TOURNAMENT,
    load_rows,
    rendered_tables,
    short_endpoint,
)
from .permission_world import CHECKIN, DRAFT, PLAYING


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ROUTE_ROLE_ROWS = load_rows(ROUTE_ROLE_FILE)
FOREIGN_ID_ROWS = load_rows(FOREIGN_ID_FILE)


def test_target_tables_are_current():
    """The tables in the package equal what the rules give (renew them
    with `permission_targets.py`)."""
    for path, text in rendered_tables().items():
        assert path.read_text(encoding='utf-8') == text, path.name


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', ROUTE_ROLE_ROWS, ids=lambda row: row['cell'])
def test_route_role(permission_env, row):
    actual = _route_role_outcome(permission_env, row)
    record_matrix_cell(row['cell'])
    assert_cell(row, actual)


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', FOREIGN_ID_ROWS, ids=lambda row: row['cell'])
def test_foreign_id(permission_env, row):
    actual = _foreign_id_outcome(permission_env, row)
    record_matrix_cell(row['cell'])
    assert_cell(row, actual)


# --- route × role -------------------------------------------------------------


def _route_role_outcome(env, row: dict) -> str:
    app, role = row['app'], row['role']
    shared = row['method'] == 'GET'
    if app == 'admin':
        world = env.admin_world(shared=shared)
        prepare_report_to_accept(world, env.cast, row['endpoint'])
        return _send(
            env, app, env.cast.roles.get(role), admin_call(row, world), world
        )
    if app == 'site':
        world = env.site_world(_phase(row), shared=shared)
        _prepare(env, world, row)
        call = site_call(row, world, env.cast)
        return _send(env, app, env.cast.roles.get(role), call, world)
    world = env.site_world(PLAYING, shared=True)
    return _send(env, app, None, api_call(row, world, _token(env, role)), world)


def _token(env, role: str) -> str | None:
    return {
        'no_token': None,
        'wrong_token': WRONG_TOKEN,
        'valid_token': env.api_token,
    }[role]


def _phase(row: dict) -> str:
    endpoint = short_endpoint(row)
    situation = (
        SITE_ACTIONS[endpoint][0]
        if endpoint in SITE_ACTIONS
        else VISIBLE_TOURNAMENT
    )
    if situation == CHECKIN_WINDOW_OPEN:
        return CHECKIN
    if situation.startswith(('draft', 'as_create_team')):
        return DRAFT
    return PLAYING


def _prepare(env, world, row: dict) -> None:
    endpoint, role = short_endpoint(row), row['role']
    kind = site_kind(endpoint, role)
    prepare_answer_situation(world, env.cast, endpoint, kind, role)


def _send(env, app: str, user, call, world) -> str:
    ids = (world.tournament_ids, world.party_ids)
    before = snapshot(*ids)
    with http_client(env.apps[app], user_id=user.id if user else None) as c:
        response = perform(c, call)
        categories = flash_categories(c)
    return outcome(response, categories, snapshot(*ids) != before)


# --- foreign and unknown IDs ----------------------------------------------------


def _foreign_id_outcome(env, row: dict) -> str:
    app = row['app']
    shared = row['method'] == 'GET'
    if app == 'admin':
        world = env.admin_world(shared=shared)
        prepare_report_to_accept(world, env.cast, row['endpoint'])
        values = admin_values(world, row['endpoint'])
        _replace(values, foreign_value(row, world, {}))
        user = _foreign_user(env, row)
        return _send(env, app, user, admin_call(row, world, values), world)
    if app == 'site':
        world = env.site_world(_phase(row), shared=shared)
        _prepare(env, world, row)
        endpoint = short_endpoint(row)
        values = site_values(world, env.cast, row)
        foreign = {
            'off_site_slug': env.off_site_slug(),
            'site_other': _site_other(world, env.cast, endpoint, row['role']),
        }
        _replace(values, foreign_value(row, world, foreign))
        call = site_call(row, world, env.cast, values)
        return _send(env, app, _foreign_user(env, row), call, world)
    world = env.site_world(PLAYING, shared=True)
    values = {'tournament_id': None, 'filename': ''}
    _replace(values, foreign_value(row, world, {}))
    call = api_call(row, world, env.api_token, values)
    return _send(env, app, None, call, world)


def _replace(values: dict, replacement) -> None:
    if replacement is not None:
        parameter, value = replacement
        values[parameter] = value


def _foreign_user(env, row: dict):
    roles = env.cast.roles
    return {
        SUSPENDED_ACCOUNT: roles['suspended'],
        ACCOUNT_NOT_INITIALIZED: roles['not_initialized'],
        REFEREE_OF_OTHER_TOURNAMENT: roles['referee_elsewhere'],
    }.get(row['case'], roles[row['role']])


def _site_other(world, cast, endpoint: str, role: str) -> dict:
    """IDs that belong to the other one of the two site tournaments."""
    if site_kind(endpoint, role) == 'team':
        match = world.matches.get('solo')
        participant_id = world.participant_ids['S']
        member = cast.roles['solo_participant']
    else:
        match = world.matches.get('team')
        participant_id = world.participant_ids['A']
        member = cast.roles['team_member']
    return {
        'match_id': match.id if match is not None else None,
        'participant_id': participant_id,
        'member_user_id': member.id,
    }
