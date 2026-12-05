"""
Admin: the tab "Seeding" – choose a stage, check its seeds and draw it –
for every stage type before and after the drawing, the reasons that
refuse a drawing, the roles and a form sent with errors.

(The check-in as a reason is covered in `test_tournament_day.py`.)

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import stage_structure_service
from byceps.services.tournament.stage_templates import get_stage_template

from tests.helpers import log_in_user
from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    generate,
    get_stages,
    page_text,
    pop_flashes,
    publish,
    report_all_open_duel_matches,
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
viewer_client = stage_fixtures.viewer_client

NOT_DRAWN = 'noch nicht ausgelost'
DRAW_AGAIN = 'Erneut auslosen (ersetzt die Paarungen)'
REFUSED = 'Jetzt nicht auslosbar'

# template key -> (values, players)
FORMATS = {
    'single_elimination': ({'main_stage_size': '8'}, 8),
    'double_elimination': ({'main_stage_size': '8'}, 8),
    'groups_and_knockout': (
        {'main_stage_size': '8', 'main_stage_type': 'single_elimination'},
        12,
    ),
    'swiss_and_knockout': (
        {
            'main_stage_size': '8',
            'main_stage_type': 'single_elimination',
            'swiss_threshold': 3,
        },
        16,
    ),
    'league': ({}, 4),
    'swiss': ({'swiss_threshold': 3}, 8),
    'ffa_points': ({'placement_points': '1: 10\n2: 6\n3: 4\n4: 2'}, 8),
    'ffa_knockout': (
        {'main_stage_size': '8', 'max_players_per_match': 4},
        8,
    ),
    'flatout2': (
        {
            'main_stage_size': '8',
            'max_players_per_match': 8,
            'use_preliminary': False,
        },
        8,
    ),
}


@pytest.fixture(scope='module')
def admin_client(tourney_app, make_client, make_admin):
    """A tournament admin without the permission to manage."""
    admin = make_admin({'admin.access', 'tournament.view', 'tournament.admin'})
    log_in_user(admin.id)
    return make_client(tourney_app, user_id=admin.id)


@pytest.fixture
def make_format(make_tournament, add_players, manager):
    def _make(key, players=None):
        template = get_stage_template(key)
        values, default_players = FORMATS[key]
        tournament = make_tournament(template.mode)
        add_players(tournament, default_players if players is None else players)
        stage_structure_service.create_structure(
            tournament,
            template,
            template.default_values(tournament.participant_limit) | values,
            manager,
        ).unwrap()
        return tournament

    return _make


def _tab(client, tournament, stage=None):
    query = '?tab=seeding'
    if stage is not None:
        query += f'&stage_id={stage.id}'
    response = client.get(tournament_path(tournament) + query)
    assert response.status_code == 200
    return page_text(response)


def _form_action(tournament, stage) -> str:
    return f'/tournaments/{tournament.id}/stages/{stage.id}/generate'


# every stage type before and after the drawing


@pytest.mark.parametrize('key', sorted(FORMATS))
def test_the_first_stage_can_be_drawn(manager_client, make_format, key):
    tournament = make_format(key)
    first = get_stages(tournament)[0]

    text = _tab(manager_client, tournament)

    assert 'Setzliste' in text
    assert NOT_DRAWN in text
    assert REFUSED not in text
    assert _form_action(tournament, first) in text


# A FlatOut 2 stage is prepared by hand (see `test_flatout2.py`).
@pytest.mark.parametrize('key', sorted(set(FORMATS) - {'flatout2'}))
def test_the_drawn_stage_is_shown_as_drawn(manager_client, make_format, key):
    tournament = make_format(key)
    first = get_stages(tournament)[0]

    response = generate(manager_client, tournament, first)
    assert response.status_code == 302, pop_flashes(manager_client)
    pop_flashes(manager_client)
    location = response.headers['Location']
    assert '?tab=seeding&stage_id=' in location

    text = page_text(manager_client.get(location))

    assert '>ausgelost<' in text
    assert NOT_DRAWN not in text


def test_without_stages_the_tab_says_so(manager_client, make_tournament):
    tournament = make_tournament()

    text = _tab(manager_client, tournament)

    assert 'Keine Phasen vorhanden.' in text


def test_the_tab_preselects_the_stage_to_draw_next(
    manager_client, make_format, manager
):
    tournament = make_format('single_elimination')
    (stage,) = get_stages(tournament)

    assert f'value="{stage.id}" selected' in _tab(manager_client, tournament)


# reasons


def test_too_few_participants_refuse_the_drawing(manager_client, make_format):
    tournament = make_format('single_elimination', players=1)
    (stage,) = get_stages(tournament)

    text = _tab(manager_client, tournament)

    assert REFUSED in text
    assert _form_action(tournament, stage) not in text


def test_a_drawn_stage_without_results_can_be_drawn_again(
    manager_client, make_format
):
    tournament = make_format('single_elimination')
    (stage,) = get_stages(tournament)
    generate(manager_client, tournament, stage)
    pop_flashes(manager_client)

    text = _tab(manager_client, tournament, stage)

    assert DRAW_AGAIN in text
    assert 'Erweitert: erneut auslosen' in text


def test_a_result_refuses_drawing_again(manager_client, make_format, manager):
    tournament = make_format('single_elimination')
    (stage,) = get_stages(tournament)
    generate(manager_client, tournament, stage)
    publish(tournament, manager)
    report_open_duel_matches(manager_client, tournament)

    text = _tab(manager_client, tournament, stage)

    assert REFUSED in text
    assert DRAW_AGAIN not in text
    assert 'im Reiter „Struktur“ zurück' in text


def test_the_main_stage_waits_for_its_preliminary_round(
    manager_client, make_format
):
    tournament = make_format('groups_and_knockout')
    preliminary, main = get_stages(tournament)[:2]
    generate(manager_client, tournament, preliminary)
    pop_flashes(manager_client)

    text = _tab(manager_client, tournament, main)

    assert REFUSED in text
    assert _form_action(tournament, main) not in text


def test_the_main_stage_seeds_follow_the_group_ranking(
    manager_client, make_format, manager
):
    tournament = make_format('groups_and_knockout')
    preliminary, main = get_stages(tournament)[:2]
    generate(manager_client, tournament, preliminary)
    publish(tournament, manager)
    groups = [
        stage
        for stage in get_stages(tournament)
        if stage.settings.get('builder_role') == 'preliminary_group'
    ]
    report_all_open_duel_matches(manager_client, tournament, groups)

    text = _tab(manager_client, tournament, main)

    assert 'folgen der Rangliste ihrer Vorrunde' in text
    assert 'Punkte, dann der direkte Vergleich' in text


# roles


@pytest.mark.parametrize('client_name', ['viewer_client', 'admin_client'])
def test_without_manage_the_tab_offers_no_drawing(
    request, make_format, client_name
):
    client = request.getfixturevalue(client_name)
    tournament = make_format('single_elimination')
    (stage,) = get_stages(tournament)

    text = _tab(client, tournament)

    assert 'Setzliste' in text
    assert NOT_DRAWN in text
    assert _form_action(tournament, stage) not in text


# a form sent with errors


def test_a_form_with_errors_shows_the_tab_again(manager_client, make_format):
    tournament = make_format('single_elimination')
    (stage,) = get_stages(tournament)
    form = manager_client.get(
        f'{tournament_path(tournament)}?tab=seeding&stage_id={stage.id}'
    )
    seeds = sorted(
        set(
            part.split('"')[0]
            for part in form.get_data(as_text=True).split('name="manual_seed_')[
                1:
            ]
        )
    )

    response = manager_client.post(
        f'{tournament_path(tournament)}/stages/{stage.id}/generate',
        data={f'manual_seed_{participant_id}': '1' for participant_id in seeds},
    )

    assert response.status_code == 200
    text = page_text(response)
    assert 'Setzliste' in text
    assert _form_action(tournament, stage) in text
    assert get_stages(tournament)[0].id == stage.id
