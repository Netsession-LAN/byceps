"""
The stage form offers FlatOut 2 only 6 to 8 players per match, as the
service requires.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from byceps.services.tournament.models import TournamentMode

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    tournament_path,
)


_no_stale_flashes = stage_fixtures._no_stale_flashes
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
tourney_app = stage_fixtures.tourney_app


def test_the_flatout2_choice_offers_6_to_8(manager_client, make_tournament):
    tournament = make_tournament(TournamentMode.ffa)

    body = manager_client.get(
        f'{tournament_path(tournament)}/stages/create'
    ).get_data(as_text=True)

    select = body.split('data-flatout2-max-players-select', 1)[1]
    select = select.split('</select>', 1)[0]
    assert re.findall(r'<option value="(\d+)"', select) == ['6', '7', '8']
