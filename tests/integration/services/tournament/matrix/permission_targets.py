"""
The target tables of the permission matrix,
every route × role and every foreign or unknown ID, built from the
routes of the inventory.

The expected outcome of a cell is not read from the code. The rules
below come from the documentation (`docs/features/tournament/*.rst`)
and from decisions where it says nothing; the `source` of every cell
names where (quoted as written there). Change a rule, not a cell, and
write the tables anew with::

    uv run python -m tests.integration.services.tournament.matrix.permission_targets

Expected outcomes: `allowed`; `login` (redirect to the login);
`403`; `404`; `401` (API without a valid token); `refused` (403, or an
error message with a redirect; nothing changed, never 2xx with an
effect, never 5xx); `404_or_refused` (a writing action on a sub-object
with an unknown or foreign ID: 404 or a refusal, nothing changed).

The rules carry the corrections after the first run of the state and
permission tables; a corrected cell names the former target and the
reason in its `source` (`correction()`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import csv
from io import StringIO
from pathlib import Path

from .inventory import load_target
from .permission_answers import ANSWER_ACTIONS


PERM_VIEW = 'perm:tournament.view'


ALLOWED, LOGIN, REFUSED = 'allowed', 'login', 'refused'
NOT_FOUND_OR_REFUSED = '404_or_refused'
FIXED, ASSUMPTION = 'fixed', 'assumption'

ADMIN_ROLES = (
    'anon',
    'user_without_tournament_permission',
    'view_only',
    'manage',
    'admin_assigned_without_view',
    'admin_not_assigned',
    'view_plus_assigned_referee',
)
SITE_ROLES = (
    'anon',
    'user_without_ticket',
    'ticket_not_in_tournament',
    'solo_participant',
    'captain',
    'team_member',
    'substitute',
    'captain_of_other_team',
    'opponent_in_same_match',
    'referee_not_participating',
)
API_ROLES = ('no_token', 'wrong_token', 'valid_token')

ROUTE_ROLE_FILE = Path(__file__).with_name('permission_route_role.csv')
FOREIGN_ID_FILE = Path(__file__).with_name('permission_foreign_ids.csv')
ROUTE_ROLE_COLUMNS = (
    'cell', 'app', 'method', 'rule', 'endpoint', 'guard', 'role',
    'situation', 'expected', 'source', 'status', 'question',
)  # fmt: skip
FOREIGN_ID_COLUMNS = (
    'cell', 'app', 'method', 'rule', 'endpoint', 'parameter', 'case',
    'role', 'expected', 'source', 'status',
)  # fmt: skip

ORG = 'organizing.rst'
PLAY = 'playing.rst'
SETUP = 'setup.rst'
REGISTRATION_SOURCE = PLAY + ':84-96'
# Foreign or unknown ids answer 404 or are refused without effect.
OBJECT_RULE = 'object protection'


def correction(reason: str) -> str:
    """The note a cell corrected after the first run carries."""
    return f'; {reason}'


# --- situations a cell is checked in ----------------------------------------

OWN_TOURNAMENT = 'own_tournament'
VISIBLE_TOURNAMENT = 'visible_tournament'
CHECKIN_WINDOW_OPEN = 'checkin_window_open'
PLAYING_MATCH_OF_ROLE = 'playing_match_of_role'
PLAYING_MATCH_READY_BOTH_CONFIRM = 'playing_match_ready_both_confirm'
DRAFT_REGISTRATION_OPEN_SOLO = 'draft_registration_open_solo'
DRAFT_REGISTRATION_OPEN_TEAM = 'draft_registration_open_team'
AS_CREATE_TEAM = 'as_create_team'
AS_CREATE_TEAM_VALID_INVITE_CODE = 'as_create_team_valid_invite_code'
DRAFT_BEFORE_ROSTER_LOCK = 'draft_before_roster_lock'
DRAFT_BEFORE_ROSTER_LOCK_OWN_TEAM = 'draft_before_roster_lock_own_team'

# --- admin --------------------------------------------------------------------


def admin_cell(route: dict, role: str) -> tuple[str, str, str]:
    guard = route['guard']
    if guard == 'none':
        return ALLOWED, 'static files without protection', FIXED
    if role == 'anon':
        return '403', ADMIN_ANON_SOURCE, FIXED
    if role == 'manage' and guard == PERM_VIEW:
        return '403', MANAGE_WITHOUT_VIEW_SOURCE, FIXED
    if role == 'manage':
        return ALLOWED, SETUP + ':56-60', FIXED
    if guard == PERM_VIEW:
        may = role in {'view_only', 'view_plus_assigned_referee'}
        return (ALLOWED if may else '403'), f'{SETUP}:53-55; {ORG}:5-7', FIXED
    if guard == 'perm:tournament.manage':
        return '403', SETUP + ':56-60, 113-115', FIXED
    return _referee_cell(role)


ADMIN_ANON_SOURCE = (
    'byceps/util/views.py:91-102 (permission_required answers 403, the '
    'admin application never redirects to the login)' + correction('was login')
)
MANAGE_WITHOUT_VIEW_SOURCE = (
    SETUP + ':53-55 (tournament.view is a permission of its own: without '
    'it the tournament system is not visible in the admin application; the '
    'roles that come with it always have both)'
    + correction(
        'was allowed; the role of the matrix has tournament.manage without '
        'tournament.view'
    )
)


def _referee_cell(role: str) -> tuple[str, str, str]:
    if role == 'view_plus_assigned_referee':
        return ALLOWED, SETUP + ':102-112', FIXED
    if role == 'admin_assigned_without_view':
        return (
            ALLOWED,
            SETUP + ':102-112 (the permission depends on tournament.admin + '
            'assignment; pages stay 403)',
            ASSUMPTION,
        )
    return '403', SETUP + ':102-116', FIXED


# --- site -------------------------------------------------------------------

# Short keys of the site roles after `anon`.
ROLE_KEY = dict(zip(SITE_ROLES[1:], 'NTSCMEFOR', strict=True))


def _by_key(allowed: str) -> dict[str, str]:
    """Allowed for the role keys given, refused for all others."""
    return {key: ALLOWED if key in allowed else REFUSED for key in 'NTSCMEFOR'}


TEAM_MANAGEMENT = (
    DRAFT_BEFORE_ROSTER_LOCK_OWN_TEAM,
    _by_key('C'),
    PLAY + ':155-167; reference.rst:228-229 (who manages the team)',
)
SITE_ACTIONS: dict[str, tuple[str, dict[str, str], str]] = {
    'check_in_participant': (
        CHECKIN_WINDOW_OPEN, _by_key('SCFO'),
        ORG + ':428-429 (teams: the captain)',
    ),
    'post_match_chat': (
        PLAYING_MATCH_OF_ROLE, _by_key('SCMEOR'),
        'reference.rst:232-236; ' + PLAY + ':262-268',
    ),
    'report_match_result': (
        PLAYING_MATCH_READY_BOTH_CONFIRM, _by_key('SCO'),
        PLAY + ':285-288 (only the captain reports)',
    ),
    'register': (
        DRAFT_REGISTRATION_OPEN_SOLO, _by_key('TR'),
        REGISTRATION_SOURCE + ' (ticket required, nobody twice)',
    ),
    'create_team': (
        DRAFT_REGISTRATION_OPEN_TEAM, _by_key('TR'), REGISTRATION_SOURCE,
    ),
    'create_team_form': (AS_CREATE_TEAM, _by_key('TR'), REGISTRATION_SOURCE),
    'join_team': (
        AS_CREATE_TEAM_VALID_INVITE_CODE, _by_key('TR'),
        REGISTRATION_SOURCE + '; ' + PLAY + ':126',
    ),
    'unregister': (
        DRAFT_BEFORE_ROSTER_LOCK, _by_key('SCMEFO'), PLAY + ':181-190',
    ),
    **{
        endpoint: TEAM_MANAGEMENT
        for endpoint in (
            'edit_team', 'regenerate_team_invite_code',
            'assign_team_captain', 'remove_team_member', 'add_team_member',
            'set_team_ready_state', 'update_team',
        )
    },
    **{e: (situation, _by_key('SCO'), source)
        for e, (situation, source) in ANSWER_ACTIONS.items()},
}  # fmt: skip


def site_cell(route: dict, role: str) -> tuple[str, str, str, str]:
    endpoint = short_endpoint(route)
    if route['guard'] == 'none':
        source = PLAY + ':12-15 (readable without login)'
        if endpoint == 'view_match':
            source += (
                '; chat messages only for users logged in (playing.rst:270-273)'
            )
        return VISIBLE_TOURNAMENT, ALLOWED, source, FIXED
    situation, expected, source = SITE_ACTIONS[endpoint]
    if role == 'anon':
        return situation, LOGIN, 'login required (' + PLAY + ':86)', FIXED
    key = ROLE_KEY[role]
    status = _site_status(key, endpoint)
    if key in OTHER_TYPE_ROLES.get(endpoint, ''):
        kind = 'team' if key in 'CMEF' else 'solo'
        reason = (
            f'was refused; the role belongs to the entrants of the {kind} '
            'tournament and is not registered in this tournament (with a '
            'ticket) - nobody is twice'
        )
        return situation, ALLOWED, source + correction(reason), status
    return situation, expected[key], source, status


# Roles of the other tournament type (solo / team) are not registered
# in this tournament and have a ticket, like role T.
OTHER_TYPE_ROLES = {
    'register': 'CMEF',
    'create_team': 'SO',
    'create_team_form': 'SO',
    'join_team': 'SO',
}


def _site_status(key: str, endpoint: str) -> str:
    # Other captain and opponent act for their own entry here; a referee
    # may play; no test reached a substitute yet (N8).
    own_entry = key in 'FO' and endpoint in {
        'check_in_participant',
        'unregister',
    }
    return ASSUMPTION if key in 'RE' or own_entry else FIXED


def short_endpoint(route: dict) -> str:
    endpoint = route['endpoint']
    return endpoint.rsplit('.', 1)[1] if '.' in endpoint else endpoint


# --- API ----------------------------------------------------------------------


def api_cell(route: dict, role: str) -> tuple[str, str, str]:
    if route['guard'] == 'none':
        source = (
            'byceps/util/framework/blueprint.py:21-25 (the blueprint helper '
            'always adds the static route; the API has no files)'
            + correction('was allowed')
        )
        return '404', source, FIXED
    source = (
        'reference.rst:230-231 (API only with a token); 401 by the '
        'BYCEPS API convention'
    )
    if role == 'valid_token':
        return ALLOWED, source, FIXED
    return '401', source, ASSUMPTION


# --- route × role ---------------------------------------------------------------


def route_role_rows(routes: list[dict]) -> list[dict]:
    rows = []
    for route in routes:
        for role in _roles_of(route):
            situation, expected, source, status = _cell(route, role)
            rows.append(
                {
                    'cell': f'route-role-{len(rows) + 1:04d}',
                    'app': route['app'],
                    'method': route['method'],
                    'rule': route['rule'],
                    'endpoint': route['endpoint'],
                    'guard': route['guard'],
                    'role': role,
                    'situation': situation,
                    'expected': expected,
                    'source': source,
                    'status': status,
                    'question': '',
                }
            )
    return rows


def _roles_of(route: dict) -> tuple[str, ...]:
    return {'admin': ADMIN_ROLES, 'site': SITE_ROLES, 'api': API_ROLES}[
        route['app']
    ]


def _cell(route: dict, role: str) -> tuple[str, str, str, str]:
    if route['app'] == 'admin':
        return OWN_TOURNAMENT, *admin_cell(route, role)
    if route['app'] == 'site':
        return site_cell(route, role)
    return VISIBLE_TOURNAMENT, *api_cell(route, role)


# --- foreign and unknown IDs ------------------------------------------------------

UNKNOWN_ID = 'unknown_id'
UNKNOWN_PARTY = 'unknown_party'
OTHER_PARTY_THAN_TOURNAMENT = 'other_party_than_tournament'
ID_OF_OTHER_TOURNAMENT = 'id_of_other_tournament'
UNKNOWN_SLUG = 'unknown_slug'
TOURNAMENT_OF_PARTY_NOT_ON_SITE = 'tournament_of_party_not_on_site'
SUSPENDED_ACCOUNT = 'suspended_account'
ACCOUNT_NOT_INITIALIZED = 'account_not_initialized'
OBJECT_OF_OTHER_PARTY = 'object_of_other_party'
REFEREE_OF_OTHER_TOURNAMENT = 'referee_of_other_tournament'
SLOT_NUMBER_NOT_IN_MATCH = 'slot_number_not_in_match'
UNKNOWN_SECTION = 'unknown_section'

ALL_PARTIES = (
    SETUP + ':93-94 (permissions apply to all parties; address without a party)'
)
PARTY_WIDE_OBJECTS = {
    'logo_asset_id': (
        ALLOWED, ORG + ':155-156 (logos apply to all parties)', FIXED,
    ),
    'category_id': (ALLOWED, ALL_PARTIES, ASSUMPTION),
    'rule_template_id': (ALLOWED, ALL_PARTIES, ASSUMPTION),
}  # fmt: skip
UNCHANGED = OBJECT_RULE + ' (data unchanged)'
VIEW_ROLE_NOTE = correction(
    'the role was manage; the role view_only checks pages with tournament.view'
)
SUB_OBJECT_NOTE = correction(
    'was 404; for writing actions a refusal without effect is enough - 404 '
    'or an error message with a redirect, never 2xx with an effect, never '
    '5xx (refused means data unchanged); reading pages stay at 404'
)
NOT_INITIALIZED_NOTE = correction(
    'was refused; BYCEPS treats an account that is not initialized like '
    'one that is not logged in (like the suspended account in the row '
    'above)'
)


def foreign_id_rows(routes: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for route in routes:
        for parameter, case, role, expected, source, status in _foreign_cases(
            route
        ):
            rows.append(
                {
                    'cell': f'foreign-id-{len(rows) + 1:04d}',
                    'app': route['app'],
                    'method': route['method'],
                    'rule': route['rule'],
                    'endpoint': route['endpoint'],
                    'parameter': parameter,
                    'case': case,
                    'role': role,
                    'expected': expected,
                    'source': source,
                    'status': status,
                }
            )
    return rows


def _foreign_cases(route: dict) -> list[tuple]:
    top = {'admin': 'manage', 'site': 'captain', 'api': 'valid_token'}[
        route['app']
    ]
    if route['app'] == 'admin' and route['guard'] == PERM_VIEW:
        top = 'view_only'  # manage without view sees no page
    cases = []
    for parameter in route['id_params']:
        if parameter != 'filename':
            cases += [
                (parameter, case, top, *rest)
                for case, *rest in _parameter_cases(route, parameter)
            ]
    if route['guard'] == 'referee':
        cases.append(
            ('tournament_id', REFEREE_OF_OTHER_TOURNAMENT,
                'view_plus_assigned_referee', '403',
                SETUP + ':102-104 (only for this tournament)', FIXED)
        )  # fmt: skip
    if route['guard'] == 'login':
        cases += [
            ('-', SUSPENDED_ACCOUNT, 'solo_participant', LOGIN, OBJECT_RULE,
                ASSUMPTION),
            ('-', ACCOUNT_NOT_INITIALIZED, 'solo_participant', LOGIN,
                OBJECT_RULE + NOT_INITIALIZED_NOTE, ASSUMPTION),
        ]  # fmt: skip
    return cases


def _parameter_cases(route: dict, parameter: str) -> list[tuple]:
    view_note = (
        VIEW_ROLE_NOTE
        if route['app'] == 'admin' and route['guard'] == PERM_VIEW
        else ''
    )
    if parameter in PARTY_WIDE_OBJECTS:
        return [
            (OBJECT_OF_OTHER_PARTY, *PARTY_WIDE_OBJECTS[parameter]),
            (UNKNOWN_ID, '404', OBJECT_RULE, FIXED),
        ]
    if parameter == 'party_id':
        cases = [(UNKNOWN_PARTY, '404', OBJECT_RULE + view_note, FIXED)]
        if 'tournament_id' in route['id_params']:
            cases.append(
                (OTHER_PARTY_THAN_TOURNAMENT, '404', UNCHANGED + view_note,
                    FIXED)
            )  # fmt: skip
        return cases
    if parameter == 'slug':
        return [
            (UNKNOWN_SLUG, '404', OBJECT_RULE, FIXED),
            (TOURNAMENT_OF_PARTY_NOT_ON_SITE, '404', OBJECT_RULE, ASSUMPTION),
        ]
    if parameter == 'section_name':
        return [(UNKNOWN_SECTION, '404', OBJECT_RULE, FIXED)]
    if parameter == 'slot_no':
        return [(SLOT_NUMBER_NOT_IN_MATCH, REFUSED, OBJECT_RULE, ASSUMPTION)]
    writes = route['method'] == 'POST' and route['app'] in {'admin', 'site'}
    if writes and parameter != 'tournament_id':  # a sub-object
        return [
            (UNKNOWN_ID, NOT_FOUND_OR_REFUSED, OBJECT_RULE + SUB_OBJECT_NOTE,
                FIXED),
            (ID_OF_OTHER_TOURNAMENT, NOT_FOUND_OR_REFUSED,
                UNCHANGED + SUB_OBJECT_NOTE, FIXED),
        ]  # fmt: skip
    cases = [(UNKNOWN_ID, '404', OBJECT_RULE + view_note, FIXED)]
    if parameter != 'tournament_id':
        cases.append(
            (ID_OF_OTHER_TOURNAMENT, '404', UNCHANGED + view_note, FIXED)
        )
    return cases


# --- files ------------------------------------------------------------------------


def render_csv(columns: tuple[str, ...], rows: list[dict]) -> str:
    buffer = StringIO()
    writer = csv.DictWriter(
        buffer, fieldnames=columns, delimiter=';', lineterminator='\n'
    )
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def rendered_tables() -> dict[Path, str]:
    routes = load_target()['routes']
    return {
        ROUTE_ROLE_FILE: render_csv(
            ROUTE_ROLE_COLUMNS, route_role_rows(routes)
        ),
        FOREIGN_ID_FILE: render_csv(
            FOREIGN_ID_COLUMNS, foreign_id_rows(routes)
        ),
    }


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f, delimiter=';'))


def main() -> None:
    for path, text in rendered_tables().items():
        path.write_text(text, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
