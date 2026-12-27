"""
Admin: the number of games of a series in the stage form.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import stage_service
from byceps.services.tournament.models import StageType, TournamentMode

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_stages,
    page_text,
    pop_flashes,
    tournament_path,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app


SETTING_KEYS = {'best_of', 'best_of_by_round'}


def _create(manager_client, tournament, **data):
    data.setdefault('result_report_mode', 'both_must_confirm')
    return manager_client.post(
        f'{tournament_path(tournament)}/stages', data=data
    )


def _update(manager_client, tournament, stage, **data):
    data.setdefault('result_report_mode', 'both_must_confirm')
    return manager_client.post(
        f'{tournament_path(tournament)}/stages/{stage.id}/update', data=data
    )


def _create_stage(tournament, manager, settings):
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='KO', settings=settings
        ),
        manager,
    ).unwrap()


def test_create_form_has_the_fields(manager_client, make_tournament):
    tournament = make_tournament()

    response = manager_client.get(
        f'{tournament_path(tournament)}/stages/create'
    )

    body = response.get_data(as_text=True)
    for name in ('best_of_stage', 'best_of_semi', 'best_of_final'):
        assert f'name="{name}"' in body
    assert '<option value="" selected>Nicht festgelegt</option>' in body
    assert '<option value="3">Bo3</option>' in body
    assert '<option value="9">Bo9</option>' in body


def test_create_stage_with_series(manager_client, make_tournament):
    tournament = make_tournament()

    response = _create(
        manager_client,
        tournament,
        type='single_elimination',
        name='KO',
        best_of_stage='1',
        best_of_semi='',
        best_of_final='9',
    )

    assert response.status_code == 302
    assert pop_flashes(manager_client) == ['Phase wurde angelegt.']
    (stage,) = get_stages(tournament)
    assert stage.settings['best_of'] == 1
    assert stage.settings['best_of_by_round'] == {'final': 9}


def test_without_values_nothing_is_stored(manager_client, make_tournament):
    tournament = make_tournament()

    _create(
        manager_client,
        tournament,
        type='single_elimination',
        name='KO',
        best_of_stage='',
        best_of_semi='',
        best_of_final='',
    )

    (stage,) = get_stages(tournament)
    assert not SETTING_KEYS & stage.settings.keys()


def test_rounds_only_for_knockout_stages(manager_client, make_tournament):
    tournament = make_tournament()

    _create(
        manager_client,
        tournament,
        type='swiss',
        name='Swiss',
        swiss_threshold='3',
        best_of_stage='3',
        best_of_final='5',
    )

    (stage,) = get_stages(tournament)
    assert stage.settings['best_of'] == 3
    assert 'best_of_by_round' not in stage.settings


def test_ffa_stage_keeps_no_series(manager_client, make_tournament):
    tournament = make_tournament(TournamentMode.ffa)

    _create(
        manager_client,
        tournament,
        type='ffa_single_elimination',
        name='Heats',
        max_players_per_match='4',
        placement_points='1: 10',
        points_per_kill='1',
        best_of_stage='3',
    )

    (stage,) = get_stages(tournament)
    assert not SETTING_KEYS & stage.settings.keys()


def test_invalid_number_is_refused(manager_client, make_tournament):
    tournament = make_tournament()

    response = _create(
        manager_client,
        tournament,
        type='single_elimination',
        name='KO',
        best_of_stage='4',
    )

    assert response.status_code == 200
    assert 'Bitte eine gültige Anzahl von Spielen wählen.' in page_text(
        response
    )
    assert get_stages(tournament) == []


def test_update_form_shows_and_clears_values(
    manager_client, make_tournament, manager
):
    tournament = make_tournament()
    stage = _create_stage(
        tournament,
        manager,
        {'best_of': 3, 'best_of_by_round': {'semi': 5, '1': 7}},
    )

    body = manager_client.get(
        f'{tournament_path(tournament)}/stages/{stage.id}/update'
    ).get_data(as_text=True)
    assert '<option value="3" selected>Bo3</option>' in body
    assert '<option value="5" selected>Bo5</option>' in body

    response = _update(
        manager_client, tournament, stage, type='single_elimination', name='KO'
    )

    assert response.status_code == 302
    (updated,) = get_stages(tournament)
    assert 'best_of' not in updated.settings
    # The number of a single round has no field and is kept.
    assert updated.settings['best_of_by_round'] == {'1': 7}
