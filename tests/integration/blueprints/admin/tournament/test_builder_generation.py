"""
Admin: stages created by the stage builder (templates): their meta
boxes, generation summaries and generating them in order.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import stage_builder_service
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.stage_builder_timing import StageTiming

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    seeding_url,
    generate,
    get_matches,
    get_stages,
    page_text,
    pop_flashes,
    publish,
    report_all_open_duel_matches,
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


@pytest.fixture(scope='module')
def build_plan(manager):
    def _wrapper(tournament, main_stage_type, main_stage_size, **kwargs):
        return stage_builder_service.build_stage_builder_plan(
            tournament.party_id,
            tournament.id,
            StageBuilderStructure(
                main_stage_type=main_stage_type,
                main_stage_size=main_stage_size,
                **kwargs,
            ),
            StageTiming(
                match_duration_minutes=None,
                max_matches_per_round=None,
                break_between_rounds_minutes=None,
            ),
            manager,
        ).unwrap()

    return _wrapper


def _by_role(tournament, role):
    return [
        stage
        for stage in get_stages(tournament)
        if stage.settings.get('builder_role') == role
    ]


def _page(client, tournament, stage, action):
    """The update form of the stage, or the tab "Seeding" with it."""
    url = f'{tournament_path(tournament)}/stages/{stage.id}/{action}'
    response = client.get(seeding_url(url) if action == 'generate' else url)
    assert response.status_code == 200, pop_flashes(client)
    return page_text(response)


def test_round_robin_preliminary_before_generation(
    manager_client, make_tournament, add_players, build_plan
):
    tournament = make_tournament()
    add_players(tournament, 12)
    build_plan(
        tournament,
        StageType.single_elimination,
        8,
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode='manual_group_count',
        round_robin_group_count=2,
    )
    (preliminary,) = _by_role(tournament, 'preliminary')
    (main,) = _by_role(tournament, 'main')

    body = _page(manager_client, tournament, preliminary, 'update')
    assert 'Vorrunden-Übersicht' in body
    assert 'Qualifikation: gleich viele pro Gruppe' in body
    assert 'Teilnehmerbasis: Bereit' in body

    body = _page(manager_client, tournament, main, 'update')
    assert 'Hauptrunde' in body
    assert 'Teilnehmerquelle: automatische Qualifikation' in body
    assert 'Größe der Hauptrunde: 8' in body

    body = _page(manager_client, tournament, preliminary, 'generate')
    assert 'Strategie: Expertenoption mit manueller Gruppenzahl' in body
    assert 'Manuell vorgegeben: 2 Gruppen' in body
    assert 'Konkrete Verteilung: 2 Gruppen à 6' in body
    assert 'Globale Rundensicht: Runde 1: 6 Matches' in body

    response = manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    assert response.status_code == 200, pop_flashes(manager_client)


def test_round_robin_preliminary_then_main_stage(
    manager_client, make_tournament, add_players, build_plan, manager
):
    tournament = make_tournament()
    add_players(tournament, 12)
    build_plan(
        tournament,
        StageType.single_elimination,
        8,
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode='standard',
    )
    (preliminary,) = _by_role(tournament, 'preliminary')
    (main,) = _by_role(tournament, 'main')

    response = generate(manager_client, tournament, preliminary)

    assert response.status_code == 302
    groups = _by_role(tournament, 'preliminary_group')
    assert len(groups) >= 2
    first_group = min(groups, key=lambda stage: stage.order_no)
    assert f'stage_id={first_group.id}' in response.headers['Location']
    pop_flashes(manager_client)

    body = _page(manager_client, tournament, first_group, 'update')
    assert 'Vorrunde Gruppe A' in body
    assert 'Teilnehmerquelle: feste Gruppenzuweisung' in body
    body = _page(manager_client, tournament, preliminary, 'update')
    assert 'bereits in echte Gruppenphasen materialisiert' in body
    view = manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    assert 'Vorrunde Gruppe A' in page_text(view)

    publish(tournament, manager)
    report_all_open_duel_matches(manager_client, tournament, groups)

    body = _page(manager_client, tournament, main, 'generate')
    assert 'manual_seed_' not in body
    # Used to say the preliminary was not needed, because the qualifiers
    # fill the main stage exactly.
    assert (
        'Die Hauptrunde wird aus den Qualifikanten der Vorrunde gespeist.'
        in body
    )
    assert 'Die Vorrunde ist aktuell nicht nötig.' not in body
    response = generate(manager_client, tournament, main)
    assert response.status_code == 302
    main_matches = get_matches(tournament, main)
    assert main_matches
    assert pop_flashes(manager_client) == [
        f'{len(main_matches)} Matches wurden ausgelost.'
    ]


def test_swiss_preliminary(
    manager_client, make_tournament, add_players, build_plan
):
    tournament = make_tournament()
    add_players(tournament, 10)
    build_plan(
        tournament,
        StageType.double_elimination,
        8,
        preliminary_type=StageType.swiss,
        swiss_threshold=2,
    )
    (preliminary,) = _by_role(tournament, 'preliminary')

    body = _page(manager_client, tournament, preliminary, 'update')
    assert 'Vorrunde' in body
    assert (
        'Swiss qualifiziert über die Gesamttabelle in die Hauptrunde.' in body
    )

    body = _page(manager_client, tournament, preliminary, 'generate')
    assert 'Qualifikation: Top 8 insgesamt aus Swiss in die Hauptrunde' in body

    response = generate(manager_client, tournament, preliminary)
    assert response.status_code == 302
    assert get_matches(tournament, preliminary)


def test_unneeded_preliminary_is_skipped(
    manager_client, make_tournament, add_players, build_plan
):
    tournament = make_tournament()
    add_players(tournament, 6)
    build_plan(
        tournament,
        StageType.single_elimination,
        8,
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode='standard',
    )
    (main,) = _by_role(tournament, 'main')

    body = _page(manager_client, tournament, main, 'generate')
    assert 'Die Vorrunde ist aktuell nicht nötig.' in body

    response = generate(manager_client, tournament, main)
    assert response.status_code == 302
    assert get_matches(tournament, main)


def test_main_stage_without_preliminary(
    manager_client, make_tournament, add_players, build_plan
):
    tournament = make_tournament()
    add_players(tournament, 4)
    build_plan(tournament, StageType.double_elimination, 8)
    (main,) = get_stages(tournament)

    body = _page(manager_client, tournament, main, 'update')
    assert 'Teilnehmerquelle: direkte bereite Teilnehmer' in body
    body = _page(manager_client, tournament, main, 'generate')
    assert (
        'Diese Hauptrunde wird direkt aus bereiten Teilnehmern ausgelost.'
        in body
    )


def test_ffa_builder_stages(
    manager_client, make_tournament, add_players, build_plan
):
    tournament = make_tournament(TournamentMode.ffa)
    add_players(tournament, 20)
    build_plan(
        tournament,
        StageType.ffa_single_elimination,
        8,
        max_players_per_match=4,
        preliminary_type=StageType.ffa_single_elimination,
    )
    stages = get_stages(tournament)
    assert len(stages) >= 2

    view = manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    assert view.status_code == 200
    for stage in stages:
        body = _page(manager_client, tournament, stage, 'update')
        assert 'Vorrunde' in body or 'Hauptrunde' in body
        assert 'Turnierplaner' not in body

    first = min(stages, key=lambda stage: stage.order_no)
    response = generate(manager_client, tournament, first)
    assert response.status_code == 302
    assert get_matches(tournament)


def test_flatout2_builder_stages(
    manager_client, make_tournament, add_players, build_plan
):
    tournament = make_tournament(TournamentMode.ffa, game='FlatOut 2')
    add_players(tournament, 24)
    build_plan(
        tournament,
        StageType.ffa_flatout2_single_elimination,
        8,
        max_players_per_match=8,
        preliminary_type=StageType.ffa_flatout2_single_elimination,
    )
    stages = get_stages(tournament)
    assert len(stages) >= 2
    assert {stage.type for stage in stages} == {
        StageType.ffa_flatout2_single_elimination
    }

    view = manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    assert view.status_code == 200
    assert 'FlatOut-2-Phase' in page_text(view)
    for stage in stages:
        body = _page(manager_client, tournament, stage, 'update')
        assert 'Struktur' in body
        assert 'Turnierplaner' not in body
