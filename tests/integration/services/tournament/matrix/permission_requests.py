"""
One request of the permission matrix: the address with the IDs of the
world filled in, the form data of the action, and the outcome as the
target tables name it.

Outcome: `401`, `403`, `404` or any other 4xx/5xx status; `login`
(redirect to the login); `refused` (an error message, nothing
changed); `allowed`. A refusal that changed the stored state is named
`refused, but changed`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re

from sqlalchemy import select

from byceps.database import db

from .evidence_recorder import LOGIN_PATH_MARKER


TOURNAMENT_CSS = 'style/tournament.css'
BASE_URLS = {
    'admin': 'http://admin.acmecon.test',
    'site': 'http://www.acmecon.test',
    'api': 'http://api.ns.test',
}
STATIC_FILES = {
    'tournament_admin.assets.static': 'bracket.js',
    'tournament_admin.static': TOURNAMENT_CSS,
    'tournament.assets.static': 'bracket.js',
    'tournament.static': TOURNAMENT_CSS,
    'v1.tournament_api.static': TOURNAMENT_CSS,
}
ERROR_CATEGORY = 'danger'
REFUSED_OUTCOMES = frozenset({'401', '403', '404', 'login', 'refused'})
CHANGED_ON_REFUSAL = 'refused, but changed'
NOT_COMPARED_TABLES = frozenset({'tournament_api_request_metrics'})

_PARAMETER = re.compile(r'<(?:[a-z]+:)?([a-z_]+)>')


@dataclass(frozen=True, kw_only=True)
class Call:
    method: str
    url: str
    data: dict | None = None
    headers: dict | None = None


def build_url(app: str, rule: str, values: dict) -> str:
    def fill(match: re.Match) -> str:
        return str(values[match.group(1)])

    return BASE_URLS[app] + _PARAMETER.sub(fill, rule)


def perform(client, call: Call):
    if call.method == 'GET':
        return client.get(call.url, headers=call.headers)
    return client.post(call.url, data=call.data or {}, headers=call.headers)


def outcome(response, categories: list[str], changed: bool) -> str:
    status = response.status_code
    location = response.headers.get('Location', '') or ''
    if status >= 400:
        result = str(status)
    elif 300 <= status < 400 and LOGIN_PATH_MARKER in location:
        result = 'login'
    elif ERROR_CATEGORY in categories:
        result = 'refused'
    else:
        result = 'allowed'
    if changed and result in REFUSED_OUTCOMES:
        return CHANGED_ON_REFUSAL
    return result


def flash_categories(client) -> list[str]:
    """The categories of the messages flashed. BYCEPS flashes a
    `FlashMessage` whose category travels inside the message (stored
    in the session as a dict)."""
    with client.session_transaction() as session:
        flashes = session.pop('_flashes', [])
    return [_category(category, message) for category, message in flashes]


def _category(category: str, message) -> str:
    if isinstance(message, dict):
        return message.get('category') or category
    return getattr(message, 'category', None) or category


def matches(app: str, expected: str, actual: str) -> bool:
    """Whether the outcome is the expected one. In the admin app, the permission tables
    checks access only: an error message after the permission check
    (e.g. because of the form data) is still access (the effect is
    the state tables'). A writing action on an unknown or foreign sub-object may
    answer 404 or refuse (`404_or_refused`); `outcome` has already made
    sure that nothing changed."""
    if expected == actual:
        return True
    if expected == 'refused':
        return actual == '403'
    if expected == '404_or_refused':
        return actual in {'404', 'refused', '403'}
    return app == 'admin' and expected == 'allowed' and actual == 'refused'


# --- state ------------------------------------------------------------------


def snapshot(tournament_ids: set, party_ids: set) -> str:
    """A hash of every stored row that belongs to the tournaments or
    parties given (directly, or via a match or participant)."""
    db.session.expire_all()
    tables = _tournament_tables()
    keys = {
        'tournament_id': set(tournament_ids),
        'party_id': set(party_ids),
        'match_id': _ids(tables, 'tournament_matches', tournament_ids),
        'participant_id': _ids(
            tables, 'tournament_participants', tournament_ids
        ),
    }
    digest = hashlib.sha256()
    for name in sorted(tables):
        for row in _rows(tables[name], keys):
            digest.update(repr(row).encode('utf-8'))
    return digest.hexdigest()


def _tournament_tables() -> dict:
    return {
        name: table
        for name, table in db.metadata.tables.items()
        if name.startswith('tournament') and name not in NOT_COMPARED_TABLES
    }


def _ids(tables: dict, name: str, tournament_ids: set) -> set:
    table = tables[name]
    return set(
        db.session.scalars(
            select(table.c.id).where(table.c.tournament_id.in_(tournament_ids))
        )
    )


def _rows(table, keys: dict) -> list:
    for column_name, values in keys.items():
        if column_name in table.c:
            column = table.c[column_name]
            query = select(table).where(column.in_(values))
            return sorted(
                (tuple(map(str, row)) for row in db.session.execute(query)),
            )
    if table.name == 'tournaments':
        query = select(table).where(table.c.id.in_(keys['tournament_id']))
        return sorted(tuple(map(str, row)) for row in db.session.execute(query))
    return []
