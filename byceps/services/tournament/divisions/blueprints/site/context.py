"""
byceps.services.tournament.divisions.blueprints.site.context
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What the tournament page shows of the divisions: the division of the
user's own entry, and all divisions with their times.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from byceps.services.tournament.divisions.division_queries import (
    count_members,
    get_division_ids_by_participant,
    get_divisions,
)


def collect_tournament_context(
    _party_id: Any, tournament: Any
) -> dict[str, Any]:
    divisions = get_divisions(tournament.id)
    if not divisions:
        return {}

    divisions_by_id = {division.id: division for division in divisions}
    return {
        'site_divisions': divisions,
        'site_division_member_counts': {
            division.id: count_members(division.id) for division in divisions
        },
        'site_division_by_participant_id': {
            participant_id: divisions_by_id[division_id]
            for participant_id, division_id in get_division_ids_by_participant(
                tournament.id
            ).items()
        },
    }
