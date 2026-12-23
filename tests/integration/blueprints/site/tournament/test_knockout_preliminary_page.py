"""
The preliminaries page shows a knockout preliminary round: planned,
drawn and played, its participants in the order in which they advance.
A round that stops early has no final.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

import pytest

from byceps.services.tournament import generation_participants
from byceps.services.tournament.knockout_preliminary.planner_option import (
    PLAY_OUT_WITH_THIRD_PLACE,
    STOP,
)

from tests.helpers import http_client
from tests.integration.services.tournament.knockout_preliminary_helpers import (
    make_players,
    plan_knockout_tournament,
    play_preliminary,
    start_preliminary,
)


def _page(site_app, tournament) -> str:
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}/preliminaries'
    with http_client(site_app) as client:
        response = client.get(url)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _plan(party, admin_user, make_user, make_ticket_category, mode):
    players = make_players(make_user, 12)
    setup = plan_knockout_tournament(
        party,
        admin_user,
        players,
        make_ticket_category,
        main_size=8,
        mode=mode,
    )
    return setup, {player.id: player.screen_name for player in players}


def test_planned_round_is_shown_before_the_draw(
    site_app, party, admin_user, make_user, make_ticket_category
):
    setup, _ = _plan(party, admin_user, make_user, make_ticket_category, STOP)

    body = _page(site_app, setup.tournament)

    assert 'Die Einteilung der Vorrunde steht fest' in body


@pytest.mark.parametrize(
    ('mode', 'has_final'), [(STOP, False), (PLAY_OUT_WITH_THIRD_PLACE, True)]
)
def test_played_round_lists_who_advances_first(
    site_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    mode,
    has_final,
):
    setup, _ = _plan(party, admin_user, make_user, make_ticket_category, mode)
    start_preliminary(party, admin_user, setup)
    play_preliminary(party, admin_user, setup)
    qualifiers = generation_participants.get_stage_generation_participants(
        party.id, setup.tournament.id, setup.main.id
    ).unwrap()

    body = _page(site_app, setup.tournament)

    ranking = body[body.index('tournament-ranking-table') :]
    ranking = ranking[: ranking.index('</table>')]
    names = re.findall(
        r'tournament-ranking-participant-link"[^>]*>([^<]+)<', ranking
    )
    assert len(names) == 12
    assert names[:8] == [qualifier.name for qualifier in qualifiers]
    assert ('aria-label="Final"' in body) is has_final
    assert ('aria-label="Consolation Final"' in body) is has_final
