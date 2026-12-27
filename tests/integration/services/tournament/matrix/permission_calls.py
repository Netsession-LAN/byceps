"""
Which user sends which request for a cell of the permission matrix.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import uuid4

from tests.helpers import generate_token

from .permission_answers import answer_data
from .permission_requests import STATIC_FILES, Call, build_url
from .permission_targets import (
    ACCOUNT_NOT_INITIALIZED,
    ID_OF_OTHER_TOURNAMENT,
    OBJECT_OF_OTHER_PARTY,
    OTHER_PARTY_THAN_TOURNAMENT,
    REFEREE_OF_OTHER_TOURNAMENT,
    ROLE_KEY,
    SLOT_NUMBER_NOT_IN_MATCH,
    SUSPENDED_ACCOUNT,
    TOURNAMENT_OF_PARTY_NOT_ON_SITE,
    UNKNOWN_ID,
    UNKNOWN_PARTY,
    UNKNOWN_SECTION,
    UNKNOWN_SLUG,
    short_endpoint,
)


TEAM_ENDPOINTS = frozenset(
    {
        'create_team', 'create_team_form', 'join_team', 'edit_team',
        'regenerate_team_invite_code', 'assign_team_captain',
        'remove_team_member', 'add_team_member', 'set_team_ready_state',
        'update_team', 'view_team',
    }
)  # fmt: skip
SOLO_ENDPOINTS = frozenset({'register', 'view_player'})
TEAM_ROLE_KEYS = frozenset('CMEF')
WRONG_TOKEN = 'not-a-token'  # noqa: S105


# --- site -------------------------------------------------------------------


def site_kind(endpoint: str, role: str) -> str:
    """The tournament the request goes to: team or solo."""
    if endpoint in TEAM_ENDPOINTS:
        return 'team'
    if endpoint in SOLO_ENDPOINTS:
        return 'solo'
    return 'team' if ROLE_KEY.get(role) in TEAM_ROLE_KEYS else 'solo'


def site_values(world, cast, row: dict) -> dict:
    endpoint = short_endpoint(row)
    kind = site_kind(endpoint, row['role'])
    tournament = world.team if kind == 'team' else world.solo
    ids = world.participant_ids
    match = world.matches.get(kind)
    return {
        'slug': tournament.slug,
        'match_id': match.id if match is not None else uuid4(),
        'participant_id': ids['A'] if kind == 'team' else ids['S'],
        'member_user_id': cast.roles['team_member'].id,
        'filename': STATIC_FILES.get(row['endpoint'], ''),
    }


def site_data(world, cast, endpoint: str, match_id) -> dict | None:
    answer = answer_data(endpoint, match_id)
    if answer is not None:
        return answer
    token = generate_token(6)
    return {
        'report_match_result': {'slot_1_points': '1', 'slot_2_points': '0'},
        'post_match_chat': {'body': 'Good luck ' + token},
        'create_team': {'name': 'New team ' + token},
        'join_team': {'invite_code': world.invite_code},
        'add_team_member': {
            'screen_name': cast.players['newcomer'].screen_name
        },
        'set_team_ready_state': {'ready': 'true'},
        'update_team': {'name': 'Renamed ' + token},
    }.get(endpoint)


def site_call(row: dict, world, cast, values: dict | None = None) -> Call:
    endpoint = short_endpoint(row)
    values = values or site_values(world, cast, row)
    return Call(
        method=row['method'],
        url=build_url('site', row['rule'], values),
        data=site_data(world, cast, endpoint, values['match_id']),
    )


# --- admin ------------------------------------------------------------------


def admin_values(world, endpoint: str) -> dict:
    kind = 'sponsor' if 'sponsor' in endpoint else 'tournament'
    return {
        **world.ids,
        'logo_asset_id': world.ids[f'{kind}_logo_asset_id'],
        'filename': STATIC_FILES.get(endpoint, ''),
    }


# The structure is created from a named template; without one the route
# answers 400 before it looks at anything else.
ADMIN_DATA = {
    'tournament_admin.structure_create': {'template': 'single_elimination'},
}


def admin_call(row: dict, world, values: dict | None = None) -> Call:
    values = values or admin_values(world, row['endpoint'])
    return Call(
        method=row['method'],
        url=build_url('admin', row['rule'], values),
        data=ADMIN_DATA.get(row['endpoint']),
    )


# --- API --------------------------------------------------------------------


def api_call(row: dict, world, token: str | None, values=None) -> Call:
    headers = {} if token is None else {'Authorization': f'Bearer {token}'}
    values = values or {
        'tournament_id': world.solo.id,
        'filename': STATIC_FILES.get(row['endpoint'], ''),
    }
    # The API names the party in the query (`?party_id=`).
    query = f'?party_id={world.party.id}'
    return Call(
        method=row['method'],
        url=build_url('api', row['rule'], values) + query,
        headers=headers,
    )


# --- foreign and unknown IDs --------------------------------------------------


FIXED_FOREIGN_VALUES = {
    UNKNOWN_PARTY: 'no-such-party',
    UNKNOWN_SLUG: 'no-such-tournament',
    UNKNOWN_SECTION: 'no-such-section',
    SLOT_NUMBER_NOT_IN_MATCH: 99,
}
OTHER_OBJECT_CASES = frozenset(
    {OTHER_PARTY_THAN_TOURNAMENT, ID_OF_OTHER_TOURNAMENT, OBJECT_OF_OTHER_PARTY}
)


def foreign_value(row: dict, world, foreign) -> tuple[str, object] | None:
    """The route parameter to replace, and its value, for a case; `None`
    if the case changes the user, not the address."""
    parameter, case = row['parameter'], row['case']
    if case == UNKNOWN_ID:
        return parameter, uuid4()
    if case in FIXED_FOREIGN_VALUES:
        return parameter, FIXED_FOREIGN_VALUES[case]
    if case == TOURNAMENT_OF_PARTY_NOT_ON_SITE:
        return parameter, foreign['off_site_slug']
    if case in OTHER_OBJECT_CASES:
        return parameter, _other_id(row, world, foreign, parameter)
    return None


def _other_id(row: dict, world, foreign, parameter: str):
    if row['app'] == 'admin':
        if parameter == 'logo_asset_id':
            kind = 'sponsor' if 'sponsor' in row['endpoint'] else 'tournament'
            return world.other_ids[f'{kind}_logo_asset_id']
        return world.other_ids[parameter]
    return foreign['site_other'][parameter]


USER_CASES = frozenset(
    {SUSPENDED_ACCOUNT, ACCOUNT_NOT_INITIALIZED, REFEREE_OF_OTHER_TOURNAMENT}
)
