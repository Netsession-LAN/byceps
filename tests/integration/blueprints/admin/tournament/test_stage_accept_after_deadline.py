"""
The stage form has a checkbox to let an unanswered report stand after
the deadline, off by default.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_stages,
    tournament_path,
)


_no_stale_flashes = stage_fixtures._no_stale_flashes
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app

CHECKBOX = 'name="accept_report_after_deadline" type="checkbox"'


def test_the_create_form_offers_the_checkbox_unchecked(
    manager_client, make_tournament
):
    tournament = make_tournament()

    body = manager_client.get(
        f'{tournament_path(tournament)}/stages/create'
    ).get_data(as_text=True)

    assert CHECKBOX in body
    assert f'checked id="accept_report_after_deadline" {CHECKBOX}' not in body


@pytest.mark.parametrize('checked', [True, False])
def test_the_checkbox_is_stored(manager_client, make_tournament, checked):
    tournament = make_tournament()
    data = {
        'type': 'single_elimination',
        'name': 'KO',
        'result_report_mode': 'both_must_confirm',
    }
    if checked:
        data['accept_report_after_deadline'] = 'y'

    manager_client.post(f'{tournament_path(tournament)}/stages', data=data)

    (stage,) = get_stages(tournament)
    assert stage.settings.get('accept_report_after_deadline', False) is checked
    update_form = manager_client.get(
        f'{tournament_path(tournament)}/stages/{stage.id}/update'
    ).get_data(as_text=True)
    assert ('checked id="accept_report_after_deadline"' in update_form) is (
        checked
    )
