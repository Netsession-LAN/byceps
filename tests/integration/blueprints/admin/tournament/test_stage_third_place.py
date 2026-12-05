"""
The stage form of a single elimination stage has a checkbox for the
match for 3rd place, on by default.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    generate,
    get_matches,
    get_stages,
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

CHECKBOX = 'name="include_consolation_final" type="checkbox"'


def test_the_create_form_offers_the_match_checked(
    manager_client, make_tournament
):
    tournament = make_tournament()

    body = manager_client.get(
        f'{tournament_path(tournament)}/stages/create'
    ).get_data(as_text=True)

    assert f'checked id="include_consolation_final" {CHECKBOX}' in body


@pytest.mark.parametrize(
    ('checked', 'expected_match_count'), [(True, 4), (False, 3)]
)
def test_the_checkbox_decides_about_the_match(
    manager_client,
    make_tournament,
    add_players,
    manager,
    checked,
    expected_match_count,
):
    tournament = make_tournament()
    add_players(tournament, 4)
    data = {
        'type': 'single_elimination',
        'name': 'KO',
        'result_report_mode': 'both_must_confirm',
    }
    if checked:
        data['include_consolation_final'] = 'y'
    manager_client.post(f'{tournament_path(tournament)}/stages', data=data)
    (stage,) = get_stages(tournament)
    update_form = manager_client.get(
        f'{tournament_path(tournament)}/stages/{stage.id}/update'
    ).get_data(as_text=True)
    publish(tournament, manager)
    generate(manager_client, tournament, stage)

    assert stage.settings['include_consolation_final'] is checked
    assert len(get_matches(tournament, stage)) == expected_match_count
    assert ('checked id="include_consolation_final"' in update_form) is checked
