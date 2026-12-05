"""
byceps.services.tournament.blueprints.site.podium
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The first three places of a closed tournament, each with its prize, for
the overview page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import TournamentStatus

from .tournament_ranking import compute_tournament_ranking


PODIUM_SIZE = 3


def build_podium_rows(party_id, tournament, prizes: list[dict]) -> list[dict]:
    """Return the podium of a closed tournament; empty before."""
    if tournament.status != TournamentStatus.closed:
        return []

    ranking = compute_tournament_ranking(
        party_id, tournament.id, is_tournament_over=True
    )
    if not ranking.has_data:
        return []

    prize_by_position = {prize['position']: prize for prize in prizes}
    return [
        {
            'rank': row['rank'],
            'participant': row['participant'],
            'prize': prize_by_position.get(row['rank']),
        }
        for row in ranking.rows
        if (row.get('rank') or PODIUM_SIZE + 1) <= PODIUM_SIZE
    ]
