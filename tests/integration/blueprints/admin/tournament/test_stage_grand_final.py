"""
Admin: the grand final option of double elimination stages in the stage
form and the stage builder.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import stage_service
from byceps.services.tournament.models import StageType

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


def _create_stage(tournament, manager, settings, name='DE'):
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.double_elimination, name=name, settings=settings
        ),
        manager,
    ).unwrap()


def _stage_url(tournament, stage, action):
    return f'{tournament_path(tournament)}/stages/{stage.id}/{action}'


@pytest.mark.parametrize(
    ('posted', 'expected'),
    [({'grand_final': 'double'}, 'double'), ({}, 'single')],
)
def test_create_stage_with_grand_final_option(
    manager_client, make_tournament, posted, expected
):
    tournament = make_tournament()

    response = manager_client.post(
        f'{tournament_path(tournament)}/stages',
        data={
            'type': 'double_elimination',
            'name': 'DE',
            'result_report_mode': 'both_must_confirm',
        }
        | posted,
    )

    assert response.status_code == 302
    assert pop_flashes(manager_client) == ['Phase wurde angelegt.']
    (stage,) = get_stages(tournament)
    assert stage.type == StageType.double_elimination
    assert stage.settings['grand_final'] == expected


def test_create_form_offers_one_double_elimination_type(
    manager_client, make_tournament
):
    tournament = make_tournament()

    response = manager_client.get(
        f'{tournament_path(tournament)}/stages/create'
    )

    body = response.get_data(as_text=True)
    assert 'value="double_elimination"' in body
    assert 'name="grand_final"' in body
    assert 'Doppelt' in body


def test_grand_final_is_not_stored_for_other_types(
    manager_client, make_tournament
):
    tournament = make_tournament()

    manager_client.post(
        f'{tournament_path(tournament)}/stages',
        data={
            'type': 'single_elimination',
            'name': 'SE',
            'grand_final': 'double',
            'result_report_mode': 'both_must_confirm',
        },
    )

    (stage,) = get_stages(tournament)
    assert 'grand_final' not in stage.settings


@pytest.mark.parametrize(
    ('initial', 'posted', 'kept'),
    [
        ({}, 'single', True),
        ({'grand_final': 'single'}, 'double', False),
        ({'grand_final': 'double'}, 'single', False),
    ],
)
def test_changing_the_grand_final_regenerates_matches(
    manager_client, make_tournament, add_players, manager, initial, posted, kept
):
    tournament = make_tournament()
    add_players(tournament, 4)
    stage = _create_stage(tournament, manager, initial)
    generate(manager_client, tournament, stage)
    pop_flashes(manager_client)

    manager_client.post(
        _stage_url(tournament, stage, 'update'),
        data={
            'type': 'double_elimination',
            'name': 'DE',
            'grand_final': posted,
            'result_report_mode': 'both_must_confirm',
        },
    )

    assert bool(get_matches(tournament, stage)) == kept


def _builder_url(tournament, step):
    return f'{tournament_path(tournament)}/stages/builder/{step}'


@pytest.mark.parametrize(
    ('grand_final', 'expected_label', 'expected_match_count'),
    [
        ('double', 'Double Elimination + Double Grand Final', 15),
        ('single', 'Double Elimination', 14),
    ],
)
def test_stage_builder_with_grand_final_option(
    manager_client,
    make_tournament,
    add_players,
    grand_final,
    expected_label,
    expected_match_count,
):
    tournament = make_tournament(participant_limit=12)
    add_players(tournament, 12)

    main = manager_client.get(_builder_url(tournament, 'main'))
    assert 'name="grand_final"' in main.get_data(as_text=True)

    manager_client.post(
        _builder_url(tournament, 'main'),
        data={
            'generation_basis': 'ready',
            'main_stage_type': 'double_elimination',
            'grand_final': grand_final,
            'main_stage_size': '8',
        },
    )
    manager_client.post(
        _builder_url(tournament, 'preliminary'),
        data={
            'use_preliminary': 'y',
            'preliminary_type': 'swiss',
            'swiss_threshold': '3',
        },
    )
    manager_client.post(_builder_url(tournament, 'timing'), data={})

    review = manager_client.get(_builder_url(tournament, 'review'))
    assert expected_label in page_text(review)

    response = manager_client.post(_builder_url(tournament, 'review'))
    assert response.status_code == 302
    pop_flashes(manager_client)
    main_stage = next(
        stage
        for stage in get_stages(tournament)
        if stage.settings.get('builder_role') == 'main'
    )
    assert main_stage.type == StageType.double_elimination
    assert main_stage.settings['grand_final'] == grand_final
    # The main stage gets its (empty) bracket right away.
    assert len(get_matches(tournament, main_stage)) == expected_match_count


def test_stage_builder_defaults_to_single_grand_final(
    manager_client, make_tournament
):
    tournament = make_tournament()

    response = manager_client.get(_builder_url(tournament, 'main'))

    assert response.status_code == 200
    assert '<option selected value="single">' in response.get_data(as_text=True)
