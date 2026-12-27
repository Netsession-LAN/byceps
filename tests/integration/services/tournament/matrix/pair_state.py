"""
The stored state of a tournament in a form that two worlds built the
same way can be compared in (pairs of concurrent actions): every
row of the tournament tables, without timestamps, with the IDs of
everything but the users replaced by `#`, and the values that are
random per world (slugs, titles, names, invite codes, keys) dropped;
a random token inside another text becomes `~`, and so does the slug of
the tournament inside a text (the link of a notification).
The audit log counts with the entries about the tournament, its
stages, matches and participants, the coin ledger with the entries
that refer to the tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import re
from typing import Any
import uuid

from sqlalchemy import select

from byceps.database import db


_UUID = re.compile(
    r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', re.I
)
_TIMESTAMP = re.compile(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}[^"\']*')
# a random token in a text (`generate_token`: hexadecimal)
_TOKEN = re.compile(r'(?<![0-9a-z-])[0-9a-f]{8,}(?![0-9a-z-])')
DROPPED = frozenset(
    {
        'id', 'slug', 'title', 'name', 'invite_code', 'idempotency_key',
        'correlation_id', 'filename', 'label', 'lock_version', 'note',
    }
)  # fmt: skip
KEYS = ('tournament_id', 'match_id', 'participant_id', 'object_id')


def normalized_state(tournament_id, user_ids: set) -> dict[str, list]:
    db.session.expire_all()
    tables = {
        name: table
        for name, table in db.metadata.tables.items()
        if name.startswith('tournament')
    }
    keys = {
        'tournament_id': {tournament_id},
        'match_id': _ids(tables['tournament_matches'], tournament_id),
        'participant_id': _ids(
            tables['tournament_participants'], tournament_id
        ),
        'stage_id': _ids(tables['tournament_stages'], tournament_id),
    }
    keys['object_id'] = set().union(*keys.values())
    users = {str(user_id) for user_id in user_ids}
    slugs = _slugs(tables['tournaments'], tournament_id)
    state = {}
    for name in sorted(tables):
        rows = _rows(tables[name], keys)
        if rows:
            state[name] = sorted(
                repr(normalized_row(row, users, slugs=slugs)) for row in rows
            )
    return state


def _slugs(table, tournament_id) -> frozenset[str]:
    query = select(table.c.slug).where(table.c.id == tournament_id)
    return frozenset(slug for slug in db.session.scalars(query) if slug)


def _ids(table, tournament_id) -> set:
    return set(
        db.session.scalars(
            select(table.c.id).where(table.c.tournament_id == tournament_id)
        )
    )


def _rows(table, keys: dict) -> list:
    if table.name == 'tournaments':
        query = select(table).where(table.c.id.in_(keys['tournament_id']))
        return [row._mapping for row in db.session.execute(query)]
    if 'reference_id' in table.c:  # the coin ledger
        tournament_ids = {str(value) for value in keys['tournament_id']}
        query = select(table).where(table.c.reference_id.in_(tournament_ids))
        return [row._mapping for row in db.session.execute(query)]
    for column_name in KEYS:
        if column_name in table.c and keys[column_name]:
            column = table.c[column_name]
            query = select(table).where(column.in_(keys[column_name]))
            return [row._mapping for row in db.session.execute(query)]
    return []


def normalized_row(
    row, users: set, dropped=DROPPED, slugs: frozenset[str] = frozenset()
) -> dict:
    return {
        column: _normalized(value, users, slugs)
        for column, value in sorted(row.items())
        if column not in dropped and not column.endswith('_at')
    }


def _normalized(value: Any, users: set, slugs: frozenset[str]) -> Any:
    if isinstance(value, uuid.UUID):
        return str(value) if str(value) in users else '#'
    if isinstance(value, dict):
        return {
            key: _normalized(inner, users, slugs)
            for key, inner in sorted(value.items())
            if key not in DROPPED and not key.endswith('_at')
        }
    if isinstance(value, list | tuple):
        return [_normalized(inner, users, slugs) for inner in value]
    if isinstance(value, str):
        return _normalized_text(value, users, slugs)
    if hasattr(value, 'isoformat'):
        return 'T'
    return value


def _normalized_text(text: str, users: set, slugs: frozenset[str]) -> str:
    for slug in slugs:
        text = text.replace(slug, '~')
    text = _UUID.sub(lambda m: m.group(0) if m.group(0) in users else '#', text)
    return _TOKEN.sub('~', _TIMESTAMP.sub('T', text))
