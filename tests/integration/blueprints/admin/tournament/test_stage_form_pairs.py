"""
Linking stages by hand: only allowed pairs of types, sources of one
type, at most two levels. Existing stages with another pair stay
usable.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.database import db
from byceps.services.tournament import match_generation, stage_service
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import StageType

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_matches,
    get_stages,
    page_text,
    pop_flashes,
    publish,
    report_open_duel_matches,
    tournament_path,
)


_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app


def _stage(tournament, manager, stage_type, name, sources=()):
    settings = {}
    if sources:
        settings = {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(s.id) for s in sources],
            'qualifier_top_n': 2,
        }
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=stage_type, name=name, settings=settings
        ),
        manager,
    )


def _post_stage(client, tournament, stage_type, sources):
    return client.post(
        f'{tournament_path(tournament)}/stages',
        data={
            'type': stage_type.value,
            'name': 'Main',
            'grand_final': 'single',
            'include_consolation_final': 'y',
            'points_per_kill': '1',
            'result_report_mode': 'both_must_confirm',
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_selection_mode': 'per_stage',
            'qualifier_top_n': '2',
            'qualifier_source_stage_ids': [str(s.id) for s in sources],
        },
    )


def test_allowed_pair_is_created(manager_client, make_tournament, manager):
    tournament = make_tournament()
    groups = _stage(
        tournament, manager, StageType.round_robin_groups, 'Groups'
    ).unwrap()

    response = _post_stage(
        manager_client, tournament, StageType.single_elimination, [groups]
    )

    assert response.status_code == 302
    assert [stage.name for stage in get_stages(tournament)] == [
        'Groups',
        'Main',
    ]


def test_refused_pair_creates_nothing(manager_client, make_tournament, manager):
    tournament = make_tournament()
    league = _stage(tournament, manager, StageType.league, 'League').unwrap()

    response = _post_stage(
        manager_client, tournament, StageType.single_elimination, [league]
    )

    assert response.status_code == 200
    assert (
        'Eine Phase vom Typ „K.-o.“ kann ihre Teilnehmer nicht '
        'aus einer Phase vom Typ „Liga“ übernehmen.'
    ) in page_text(response) + ' '.join(pop_flashes(manager_client))
    assert [stage.name for stage in get_stages(tournament)] == ['League']


def test_several_sources_of_one_type(make_tournament, manager):
    tournament = make_tournament()
    sources = [
        _stage(tournament, manager, StageType.swiss, f'Day {n}').unwrap()
        for n in (1, 2, 3)
    ]

    result = _stage(
        tournament, manager, StageType.double_elimination, 'Main', sources
    )

    assert result.is_ok()


def test_sources_of_different_types_are_refused(make_tournament, manager):
    tournament = make_tournament()
    groups = _stage(
        tournament, manager, StageType.round_robin_groups, 'Groups'
    ).unwrap()
    swiss = _stage(tournament, manager, StageType.swiss, 'Swiss').unwrap()

    result = _stage(
        tournament,
        manager,
        StageType.single_elimination,
        'Main',
        [groups, swiss],
    )

    assert result.unwrap_err() == (
        'Alle Quellphasen müssen vom selben Typ sein.'
    )
    assert len(get_stages(tournament)) == 2


def test_third_level_is_refused(make_tournament, manager):
    tournament = make_tournament()
    groups = _stage(
        tournament, manager, StageType.round_robin_groups, 'Groups'
    ).unwrap()
    main = _stage(
        tournament, manager, StageType.single_elimination, 'Main', [groups]
    ).unwrap()

    result = _stage(
        tournament, manager, StageType.double_elimination, 'Final', [main]
    )

    assert result.unwrap_err().startswith('Höchstens zwei Ebenen')
    assert len(get_stages(tournament)) == 2


def test_source_of_a_stage_cannot_get_a_source(make_tournament, manager):
    tournament = make_tournament()
    first = _stage(tournament, manager, StageType.swiss, 'First').unwrap()
    second = _stage(tournament, manager, StageType.swiss, 'Second').unwrap()
    _stage(
        tournament, manager, StageType.single_elimination, 'Main', [second]
    ).unwrap()

    result = stage_service.update_stage(
        tournament.party_id,
        tournament.id,
        second.id,
        stage_service.StageDetails(
            type=StageType.swiss,
            name='Second',
            settings={
                'participant_source_mode': 'stage_qualifiers',
                'qualifier_source_stage_ids': [str(first.id)],
                'qualifier_top_n': 2,
            },
            participant_source_only=True,
        ),
        manager,
    )

    assert result.unwrap_err().startswith('Höchstens zwei Ebenen')


def test_type_change_of_a_source_is_checked(make_tournament, manager):
    tournament = make_tournament()
    groups = _stage(
        tournament, manager, StageType.round_robin_groups, 'Groups'
    ).unwrap()
    _stage(
        tournament, manager, StageType.single_elimination, 'Main', [groups]
    ).unwrap()

    result = stage_service.update_stage(
        tournament.party_id,
        tournament.id,
        groups.id,
        stage_service.StageDetails(
            type=StageType.league, name='Groups', settings={}
        ),
        manager,
    )

    assert result.is_err()


def _make_existing_stage_with_other_pair(tournament, manager):
    """A league before a knockout stage, linked before the rule existed."""
    league = _stage(tournament, manager, StageType.league, 'League').unwrap()
    main = _stage(
        tournament, manager, StageType.single_elimination, 'Main'
    ).unwrap()
    db_main = db.session.get(DbTournamentStage, main.id)
    db_main.settings_json = {
        'participant_source_mode': 'stage_qualifiers',
        'qualifier_source_stage_ids': [str(league.id)],
        'qualifier_top_n': 2,
    }
    db.session.commit()
    return league, main


def test_existing_stage_with_other_pair_stays_usable(
    manager_client, make_tournament, manager, add_players
):
    tournament = make_tournament()
    league, main = _make_existing_stage_with_other_pair(tournament, manager)
    add_players(tournament, 4)

    page = manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    renamed = stage_service.update_stage(
        tournament.party_id,
        tournament.id,
        main.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Main renamed',
            settings=dict(get_stages(tournament)[1].settings),
        ),
        manager,
    )
    publish(tournament, manager)
    drawn = match_generation.generate_stage_matches(
        tournament.party_id, tournament.id, league.id, manager
    )
    reported = report_open_duel_matches(manager_client, tournament, [league])

    assert page.status_code == 200
    assert renamed.is_ok()
    assert drawn.is_ok()
    assert get_matches(tournament, league)
    assert reported > 0
