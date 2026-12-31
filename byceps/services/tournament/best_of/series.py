"""
byceps.services.tournament.best_of.series
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The number of games of a match: from the settings of its stage, its
round and its role in a knockout stage.

Within a request, the stage and the roles of its matches are read once.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import g, has_request_context

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.match_tags import MatchRef
from byceps.services.tournament.models import MatchID, StageID, StageType

from .roles import get_match_roles
from .settings import (
    DUEL_STAGE_TYPES,
    has_series,
    needs_roles,
    resolve_game_count,
)


def get_game_count(match: MatchRef) -> int | None:
    """Return the number of games of the match, if it is a series."""
    stage_type, settings = _get_stage(match.stage_id)
    if stage_type not in DUEL_STAGE_TYPES or not has_series(settings):
        return None

    role = None
    if needs_roles(settings):
        role = _get_roles(match.stage_id).get(match.id)

    return resolve_game_count(settings, match.round_no, role)


def _get_stage(
    stage_id: StageID,
) -> tuple[StageType | None, dict[str, Any]]:
    return _cached(('stage', stage_id), lambda: _load_stage(stage_id))


def _load_stage(
    stage_id: StageID,
) -> tuple[StageType | None, dict[str, Any]]:
    db_stage = db.session.get(DbTournamentStage, stage_id)
    if db_stage is None:
        return None, {}

    return StageType(db_stage.type), dict(db_stage.settings_json or {})


def _get_roles(stage_id: StageID) -> dict[MatchID, str]:
    return _cached(('roles', stage_id), lambda: get_match_roles(stage_id))


def _cached(key: tuple[str, Any], load):
    """Return the value from the cache of the request, if there is one."""
    if not has_request_context():
        return load()

    cache = g.setdefault('tournament_best_of_cache', {})
    if key not in cache:
        cache[key] = load()
    return cache[key]
