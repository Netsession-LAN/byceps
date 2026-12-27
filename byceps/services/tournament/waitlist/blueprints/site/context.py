"""
byceps.services.tournament.waitlist.blueprints.site.context
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask import g

from byceps.services.tournament.participant_state import (
    find_db_active_participant_for_user,
)
from byceps.services.tournament.waitlist import waitlist_queries


def collect_tournament_context(
    _party_id: Any, tournament: Any
) -> dict[str, Any]:
    if not waitlist_queries.is_enabled(tournament.id):
        return {}

    entries = waitlist_queries.get_entries(tournament.id)
    return {
        'site_waitlist_entries': entries,
        'site_waitlist_own_position': _find_own_position(tournament, entries),
    }


def _find_own_position(tournament: Any, entries: list) -> int | None:
    """Return the place of the current user's entry (solo or team) on
    the waiting list, if it is on it."""
    user = getattr(g, 'user', None)
    if not entries or user is None or not user.authenticated:
        return None

    db_participant = find_db_active_participant_for_user(tournament.id, user.id)
    if db_participant is None:
        return None

    return next(
        (
            entry.position
            for entry in entries
            if entry.participant_id == db_participant.id
        ),
        None,
    )
