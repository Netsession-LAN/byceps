"""
The texts of the stage builder fit what it offers: the FFA steps do not
promise FlatOut 2, and the round robin strategy names no
fixed main stage size.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.blueprints.admin.stage_builder_summary_lines import (
    get_round_robin_strategy_line,
)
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


@pytest.mark.parametrize('step', ['main', 'preliminary'])
def test_ffa_steps_do_not_offer_flatout2(manager_client, make_tournament, step):
    tournament = make_tournament(TournamentMode.ffa)
    url = f'{tournament_path(tournament)}/stages/builder'
    manager_client.post(
        f'{url}/main',
        data={
            'generation_basis': 'ready',
            'main_stage_type': 'ffa_single_elimination',
            'main_stage_size': '8',
            'max_players_per_match': '4',
        },
    )

    response = manager_client.get(f'{url}/{step}')

    assert response.status_code == 200
    assert 'FlatOut 2' not in response.get_data(as_text=True)


def test_round_robin_strategy_names_no_fixed_size(tourney_app):
    with tourney_app.test_request_context():
        line = get_round_robin_strategy_line('standard')

    assert '16' not in line
    assert '8' not in line
