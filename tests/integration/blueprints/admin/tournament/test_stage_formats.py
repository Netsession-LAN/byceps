"""
Admin: generate the matches of every stage format via the generation
form.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import stage_service
from byceps.services.tournament.models import StageType, TournamentMode

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    generate,
    get_matches,
    get_stages,
    page_text,
    pop_flashes,
    tournament_path,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app


PLACEMENT_POINTS = [
    {'from_place': 1, 'to_place': 1, 'points': 10},
    {'from_place': 2, 'to_place': 4, 'points': 3},
]


# (mode, stage type, stage settings, player count)
@pytest.mark.parametrize(
    'case',
    [
        (TournamentMode.duel, StageType.double_elimination, {}, 6),
        (
            TournamentMode.duel,
            StageType.double_elimination,
            {'grand_final': 'double'},
            5,
        ),
        (
            TournamentMode.duel,
            StageType.round_robin_groups,
            {'group_size': 4},
            8,
        ),
        (TournamentMode.duel, StageType.league, {'round_count': 2}, 5),
        (
            TournamentMode.duel,
            StageType.swiss,
            {'swiss_threshold': 2, 'round_count': 3},
            7,
        ),
        (
            TournamentMode.ffa,
            StageType.ffa_simple,
            {'placement_points_rules': PLACEMENT_POINTS},
            10,
        ),
        (
            TournamentMode.ffa,
            StageType.ffa_single_elimination,
            {
                'max_players_per_match': 4,
                'placement_points_rules': PLACEMENT_POINTS,
            },
            13,
        ),
    ],
)
def test_generate_stage_format(
    manager_client, make_tournament, add_players, manager, case
):
    mode, stage_type, settings, player_count = case
    tournament = make_tournament(mode)
    add_players(tournament, player_count)
    stage = stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=stage_type, name='Phase', settings=settings
        ),
        manager,
    ).unwrap()

    response = generate(manager_client, tournament, stage)

    assert response.status_code == 302
    assert 'tab=seeding' in response.headers['Location']
    matches = get_matches(tournament)
    assert matches
    match_count = len(get_matches(tournament, stage))
    assert pop_flashes(manager_client) == [
        '1 Match wurde ausgelost.'
        if match_count == 1
        else f'{match_count} Matches wurden ausgelost.'
    ]


def test_stage_overview_lists_stages(manager_client, make_tournament, manager):
    tournament = make_tournament()
    for stage_type, name in [
        (StageType.round_robin_groups, 'Gruppenphase'),
        (StageType.single_elimination, 'Finalrunde'),
    ]:
        stage_service.create_stage(
            tournament.party_id,
            tournament.id,
            stage_service.StageDetails(type=stage_type, name=name, settings={}),
            manager,
        ).unwrap()

    response = manager_client.get(f'{tournament_path(tournament)}?tab=stages')

    assert response.status_code == 200
    body = page_text(response)
    assert 'Gruppenphase' in body
    assert 'Finalrunde' in body
    assert 'Setzliste / Auslosen' in body
    assert len(get_stages(tournament)) == 2
