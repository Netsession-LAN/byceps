"""
byceps.services.tournament.blueprints.admin.prizes_tab
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The tab "Final standings and prizes": the standings, with the prize of
each place next to it. They come from the same ranking as the ranking
page of the website, so both always agree.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from markupsafe import Markup

from byceps.services.tournament.blueprints.site.body_rendering import (
    render_formatted_body_html,
)
from byceps.services.tournament.blueprints.site.tournament_ranking import (
    compute_tournament_ranking,
)
from byceps.services.tournament.models import TournamentStatus

from .public_ranking import find_public_ranking_url


@dataclass(frozen=True, kw_only=True)
class StandingsRow:
    place: int
    participant_name: str
    prize: Any | None
    # the prize text as on the website (Markdown rendered)
    prize_html: Markup | None


@dataclass(frozen=True, kw_only=True)
class PrizesTab:
    public_ranking_url: str | None
    rows: list[StandingsRow]
    # until all matches are played and the tournament is completed
    is_provisional: bool


def build_prizes_tab(party: Any, tournament: Any, prizes: list) -> PrizesTab:
    """Return the standings (none before the first result) with the
    prize of each place."""
    ranking = compute_tournament_ranking(
        party.id,
        tournament.id,
        is_tournament_over=tournament.status == TournamentStatus.closed,
    )
    prizes_by_place = {prize.position: prize for prize in prizes}
    rows = [
        StandingsRow(
            place=row['rank'],
            participant_name=row['participant'].name,
            prize=prizes_by_place.get(row['rank']),
            prize_html=_prize_html(prizes_by_place.get(row['rank'])),
        )
        for row in (ranking.rows if ranking.has_data else [])
    ]
    return PrizesTab(
        public_ranking_url=find_public_ranking_url(party, tournament),
        rows=rows,
        is_provisional=not ranking.is_final,
    )


def _prize_html(prize: Any | None) -> Markup | None:
    if prize is None:
        return None
    return render_formatted_body_html(prize.body, prize.body_format)
