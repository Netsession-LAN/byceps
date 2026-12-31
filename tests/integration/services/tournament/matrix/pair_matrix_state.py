"""
The stored state of a world of the pair matrix, comparable with
another world built the same way: every tournament the world made in
the party (`pair_state.normalized_state`), and the party's rows the
world made – categories, rule templates, logos, coin ledger entries,
the audit entries about the cast – plus the coin settings of the
party.

A world remembers the rows of the party before it is built
(`party_baseline`); only newer rows count. Positions of categories
become ranks among the world's categories, texts with random parts
(bodies, target addresses) are left out.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import select

from byceps.database import db

from .pair_state import DROPPED, normalized_row, normalized_state


PARTY_PREFIX = 'party.'
PARTY_TABLES = (
    'tournament_categories',
    'tournament_rule_templates',
    'tournament_logo_assets',
    'tournament_sponsor_logo_assets',
    'tournament_team_logo_assets',
    'tournament_coin_ledger',
)
SETTINGS_TABLES = (
    'tournament_coin_settings',
    'tournament_ticket_category_coin_settings',
)
AUDIT_TABLE = 'tournament_audit_log'
PARTY_DROPPED = DROPPED | {'body', 'target_url', 'position', 'party_id'}


def party_baseline(party_id, user_ids: set) -> dict[str, set]:
    """The IDs of the party's rows (and of the audit entries about the
    users) before a world is built."""
    tables = db.metadata.tables
    baseline = {
        name: set(_ids(tables[name], party_id))
        for name in (*PARTY_TABLES, 'tournaments')
    }
    baseline[AUDIT_TABLE] = set(_audit_ids(user_ids))
    return baseline


def pair_world_state(party_id, baseline: dict, user_ids: set) -> dict:
    db.session.expire_all()
    tables = db.metadata.tables
    users = {str(user_id) for user_id in user_ids}
    state: dict[str, list] = {}
    for tournament_id in _ids(tables['tournaments'], party_id):
        if tournament_id in baseline['tournaments']:
            continue
        for name, rows in normalized_state(tournament_id, user_ids).items():
            state.setdefault(name, []).extend(rows)
    for name in PARTY_TABLES:
        rows = _new_rows(tables[name], party_id, baseline[name])
        if rows:
            state[PARTY_PREFIX + name] = _party_rows(rows, users)
    for name in SETTINGS_TABLES:
        table = tables[name]
        query = select(table).where(table.c.party_id == party_id)
        rows = [row._mapping for row in db.session.execute(query)]
        state[PARTY_PREFIX + name] = _party_rows(rows, users)
    audit = [
        row
        for row in _audit_rows(user_ids)
        if row['id'] not in baseline[AUDIT_TABLE]
    ]
    if audit:
        state[PARTY_PREFIX + AUDIT_TABLE] = _party_rows(audit, users)
    return {name: sorted(rows) for name, rows in state.items()}


def _ids(table, party_id) -> list:
    return list(
        db.session.scalars(
            select(table.c.id).where(table.c.party_id == party_id)
        )
    )


def _new_rows(table, party_id, known: set) -> list:
    query = select(table).where(table.c.party_id == party_id)
    rows = [row._mapping for row in db.session.execute(query)]
    rows = [row for row in rows if row['id'] not in known]
    if 'position' in table.c:
        ranks = {
            row['id']: rank
            for rank, row in enumerate(
                sorted(rows, key=lambda r: r['position'])
            )
        }
        rows = [{**row, 'rank': ranks[row['id']]} for row in rows]
    return rows


def _audit_rows(user_ids: set) -> list:
    table = db.metadata.tables[AUDIT_TABLE]
    query = select(table).where(table.c.object_id.in_(user_ids))
    return [row._mapping for row in db.session.execute(query)]


def _audit_ids(user_ids: set) -> list:
    return [row['id'] for row in _audit_rows(user_ids)]


def _party_rows(rows, users: set) -> list[str]:
    return [repr(normalized_row(row, users, PARTY_DROPPED)) for row in rows]
