"""
A tournament whose group stage has no following stage cannot be
started; the box "Next step" names the reason instead of a button.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import stage_service
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import StageType, TournamentStatus

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    page_text,
    tournament_path,
)


_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app

REFUSAL = (
    'Die Gruppenphase „Gruppen“ braucht eine Folgephase, die die Besten '
    'ihrer Gruppen übernimmt.'
)
START = 'Anmeldung schließen und Turnier starten'


def _stage(tournament, manager, stage_type, name, settings=None):
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=stage_type, name=name, settings=settings or {}
        ),
        manager,
    ).unwrap()


def _open_tournament(make_tournament, add_players):
    tournament = make_tournament(visible_on_site=True, registration_open=True)
    add_players(tournament, 4)
    return tournament


def _overview(client, tournament) -> str:
    return page_text(client.get(f'{tournament_path(tournament)}?tab=overview'))


def test_group_stage_alone_refuses_the_start(
    manager_client, make_tournament, add_players, manager
):
    tournament = _open_tournament(make_tournament, add_players)
    _stage(tournament, manager, StageType.round_robin_groups, 'Gruppen')

    page = _overview(manager_client, tournament)
    response = manager_client.post(f'{tournament_path(tournament)}/publish')

    assert REFUSAL in page
    assert START not in page
    assert response.status_code == 302


def test_group_stage_with_main_stage_may_start(
    manager_client, make_tournament, add_players, manager
):
    tournament = _open_tournament(make_tournament, add_players)
    groups = _stage(
        tournament, manager, StageType.round_robin_groups, 'Gruppen'
    )
    _stage(
        tournament,
        manager,
        StageType.single_elimination,
        'Hauptrunde',
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(groups.id)],
            'qualifier_top_n': 2,
        },
    )

    page = _overview(manager_client, tournament)

    assert REFUSAL not in page
    assert START in page


def test_league_alone_may_start(
    manager_client, make_tournament, add_players, manager
):
    tournament = _open_tournament(make_tournament, add_players)
    _stage(tournament, manager, StageType.league, 'Liga')

    page = _overview(manager_client, tournament)

    assert START in page


def test_running_tournament_with_group_stage_alone_is_unaffected(
    manager_client, make_tournament, add_players, manager
):
    tournament = _open_tournament(make_tournament, add_players)
    _stage(tournament, manager, StageType.round_robin_groups, 'Gruppen')
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=TournamentStatus.live.value)
    )
    db.session.commit()

    response = manager_client.get(f'{tournament_path(tournament)}?tab=overview')

    assert response.status_code == 200
    assert REFUSAL not in page_text(response)
