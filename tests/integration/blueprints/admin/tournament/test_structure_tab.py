"""
Admin: the tab "Structure" – the template choice of a tournament
without stages, the chain of its stages, "advance" and "change
template" – for every situation and role.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    match_generation,
    result_service,
    stage_service,
    stage_structure_service,
    tournament_lifecycle_service as lifecycle,
    tournament_service,
)
from byceps.services.tournament.models import StageType, TournamentMode
from byceps.services.tournament.stage_templates import get_stage_template

from tests.helpers import generate_token, log_in_user
from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_stages,
    page_text,
    pop_flashes,
    publish,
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

SITUATIONS = ['empty', 'chain', 'drawn', 'live', 'closed']

# a main stage of 8: with 12 players, the groups are needed
GROUPS_VALUES = {
    'main_stage_size': '8',
    'main_stage_type': 'single_elimination',
}


@pytest.fixture(scope='module')
def admin_client(tourney_app, make_client, make_admin):
    """A tournament admin without the permission to manage."""
    admin = make_admin({'admin.access', 'tournament.view', 'tournament.admin'})
    log_in_user(admin.id)
    return make_client(tourney_app, user_id=admin.id)


@pytest.fixture
def make_situation(make_tournament, add_players, manager):
    def _make(situation):
        tournament = make_tournament()
        if situation != 'empty':
            _create_structure(
                tournament, manager, 'groups_and_knockout', GROUPS_VALUES
            )
        if situation == 'drawn':
            add_players(tournament, 12)
            _draw_preliminary_round(tournament, manager)
        if situation in {'live', 'closed'}:
            _replace_with_league(tournament, manager)
            add_players(tournament, 2)
            publish(tournament, manager)
        if situation == 'closed':
            _play_and_close(tournament, manager)
        return tournament

    return _make


def _create_structure(tournament, manager, key, values=None):
    template = get_stage_template(key)
    return stage_structure_service.create_structure(
        tournament,
        template,
        values or template.default_values(tournament.participant_limit),
        manager,
    ).unwrap()


def _draw_preliminary_round(tournament, manager):
    preliminary = get_stages(tournament)[0]
    match_generation.generate_stage_matches(
        tournament.party_id, tournament.id, preliminary.id, manager
    ).unwrap()


def _replace_with_league(tournament, manager):
    """Two players of a league play one match."""
    stage_structure_service.remove_structure(tournament, manager).unwrap()
    _create_structure(tournament, manager, 'league')


def _play_and_close(tournament, manager):
    (stage,) = get_stages(tournament)
    (match,) = match_generation.generate_stage_matches(
        tournament.party_id, tournament.id, stage.id, manager
    ).unwrap()
    result_service.report_result(
        tournament.party_id,
        tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=manager.id,
            idempotency_key=generate_token(),
            winner_slot=1,
            score={'display': '1:0'},
            actor_is_admin_or_referee=True,
            admin_comment='Decided.',
        ),
    ).unwrap()
    lifecycle.close_tournament(
        tournament.party_id, tournament.id, manager
    ).unwrap()


def _tab(client, tournament):
    response = client.get(f'{tournament_path(tournament)}?tab=stages')
    assert response.status_code == 200
    return page_text(response)


# page x situation x role


@pytest.mark.parametrize('situation', SITUATIONS)
def test_manager_sees_the_tab(manager_client, make_situation, situation):
    tournament = make_situation(situation)

    text = _tab(manager_client, tournament)

    is_empty = situation == 'empty'
    assert ('name="template"' in text) == is_empty
    assert ('/structure/delete' in text) == (situation == 'chain')
    assert ('/advance' in text) == (situation in {'chain', 'drawn'})
    if situation == 'drawn':
        assert 'Es wurden bereits Teilnehmer ausgelost.' in text
    if not is_empty:
        assert all(stage.name in text for stage in get_stages(tournament))


@pytest.mark.parametrize('situation', SITUATIONS)
@pytest.mark.parametrize('client_name', ['viewer_client', 'admin_client'])
def test_without_manage_the_tab_only_shows(
    request, make_situation, situation, client_name
):
    client = request.getfixturevalue(client_name)
    tournament = make_situation(situation)

    text = _tab(client, tournament)

    for action in ('name="template"', '/structure/delete', '/advance'):
        assert action not in text
    if situation != 'empty':
        assert all(stage.name in text for stage in get_stages(tournament))


@pytest.mark.parametrize('client_name', ['viewer_client', 'admin_client'])
def test_without_manage_every_action_is_forbidden(
    request, make_situation, client_name
):
    client = request.getfixturevalue(client_name)
    tournament = make_situation('chain')
    main = get_stages(tournament)[1]
    path = tournament_path(tournament)

    responses = [
        client.post(f'{path}/structure', data={'template': 'league'}),
        client.post(f'{path}/structure/delete'),
        client.post(
            f'{path}/stages/{main.id}/advance', data={'qualifier_top_n': '3'}
        ),
    ]

    assert [response.status_code for response in responses] == [403] * 3
    assert len(get_stages(tournament)) == 2


# template choice


def test_knockout_is_preselected(manager_client, make_tournament):
    text = _tab(manager_client, make_tournament())

    assert 'name="template" value="single_elimination" checked' in text


def test_template_creates_the_stages(manager_client, make_tournament):
    tournament = make_tournament()

    response = manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={
            'template': 'double_elimination',
            'double_elimination-main_stage_size': '8',
            'double_elimination-grand_final': 'double',
        },
    )

    assert response.status_code == 302
    (stage,) = get_stages(tournament)
    assert stage.type == StageType.double_elimination
    assert stage.settings['grand_final'] == 'double'
    assert stage.settings['builder_main_stage_size'] == 8


def test_template_of_the_other_mode_changes_the_mode(
    manager_client, make_tournament
):
    tournament = make_tournament()

    manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={
            'template': 'ffa_points',
            'ffa_points-placement_points': '1: 10\n2: 5',
        },
    )

    (stage,) = get_stages(tournament)
    assert stage.type == StageType.ffa_simple
    assert _reload(tournament).mode == TournamentMode.ffa


def test_unknown_template_is_refused(manager_client, make_tournament):
    tournament = make_tournament()

    response = manager_client.post(
        f'{tournament_path(tournament)}/structure', data={'template': 'nope'}
    )

    assert response.status_code == 400
    assert get_stages(tournament) == []


def test_second_structure_is_refused(manager_client, make_situation):
    tournament = make_situation('chain')

    manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={'template': 'league'},
    )

    assert len(get_stages(tournament)) == 2
    assert pop_flashes(manager_client)


def test_failed_template_keeps_the_choice(manager_client, make_tournament):
    """The FFA stage builder needs ready participants."""
    tournament = make_tournament(TournamentMode.ffa)

    response = manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={'template': 'ffa_knockout'},
    )

    assert response.status_code == 302
    assert 'template=ffa_knockout' in response.location
    assert get_stages(tournament) == []
    assert pop_flashes(manager_client)


# change template


def test_change_template_deletes_the_stages(manager_client, make_situation):
    tournament = make_situation('chain')

    manager_client.post(f'{tournament_path(tournament)}/structure/delete')

    assert get_stages(tournament) == []


@pytest.mark.parametrize('situation', ['drawn', 'live'])
def test_change_template_is_refused_once_drawn_or_started(
    manager_client, make_situation, situation
):
    tournament = make_situation(situation)
    stage_count = len(get_stages(tournament))

    manager_client.post(f'{tournament_path(tournament)}/structure/delete')

    assert len(get_stages(tournament)) == stage_count
    assert pop_flashes(manager_client)


# advance


def test_advance_writes_only_the_count_of_the_target(
    manager_client, make_situation
):
    tournament = make_situation('chain')
    preliminary, main = get_stages(tournament)

    manager_client.post(
        f'{tournament_path(tournament)}/stages/{main.id}/advance',
        data={'qualifier_top_n': '3'},
    )

    new_preliminary, new_main = get_stages(tournament)
    assert new_preliminary.settings == preliminary.settings
    assert new_main.settings == main.settings | {
        'qualifier_top_n': 3,
        'builder_auto_qualifier_count': False,
    }


@pytest.mark.parametrize('value', ['0', '129', 'x'])
def test_advance_refuses_invalid_counts(manager_client, make_situation, value):
    tournament = make_situation('chain')
    main = get_stages(tournament)[1]

    manager_client.post(
        f'{tournament_path(tournament)}/stages/{main.id}/advance',
        data={'qualifier_top_n': value},
    )

    assert get_stages(tournament)[1].settings == main.settings
    assert pop_flashes(manager_client)


def test_advance_needs_a_stage_taking_the_best(manager_client, make_situation):
    tournament = make_situation('chain')
    preliminary = get_stages(tournament)[0]

    manager_client.post(
        f'{tournament_path(tournament)}/stages/{preliminary.id}/advance',
        data={'qualifier_top_n': '2'},
    )

    assert get_stages(tournament)[0].settings == preliminary.settings
    assert pop_flashes(manager_client)


def test_advance_of_an_unknown_stage(manager_client, make_situation):
    tournament = make_situation('chain')
    other = make_situation('chain')
    stage = get_stages(other)[1]

    response = manager_client.post(
        f'{tournament_path(tournament)}/stages/{stage.id}/advance',
        data={'qualifier_top_n': '2'},
    )

    assert response.status_code == 404


def _reload(tournament):
    return tournament_service.find_tournament_for_party(
        tournament.party_id, tournament.id
    )


# arrows of the chain


def test_arrow_leads_to_the_stage_that_takes_the_best(
    manager_client, make_tournament, manager
):
    tournament = make_tournament(participant_limit=12)
    _create_structure(tournament, manager, 'groups_and_knockout', GROUPS_VALUES)

    text = _tab(manager_client, tournament)

    assert text.count('follows-previous') == 1


def test_no_arrow_between_stages_that_do_not_follow(
    manager_client, make_tournament, manager
):
    tournament = make_tournament()
    for name in ('Day 1', 'Day 2'):
        stage_service.create_stage(
            tournament.party_id,
            tournament.id,
            stage_service.StageDetails(
                type=StageType.single_elimination, name=name, settings={}
            ),
            manager,
        ).unwrap()

    text = _tab(manager_client, tournament)

    assert 'follows-previous' not in text
