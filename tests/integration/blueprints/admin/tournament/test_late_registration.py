"""
Admin page of late registration: the switch in the section
"Registration" of the settings, and adding a participant after the
start.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.late_registration import (
    late_registration_queries,
)

from tests.integration.services.tournament.late_registration_helpers import (
    make_late_registration_tournament,
    make_players,
)
from tests.integration.services.tournament.service_test_helpers import (
    _generate_matches,
)


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'


@pytest.fixture(scope='module')
def party_url(tourney_party):
    return f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}'


def _registration_section(client, party_url, tournament) -> str:
    response = client.get(
        f'{party_url}/tournaments/{tournament.id}?tab=settings'
    )
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    section = page[page.index('id="registration"') :]
    return section[: section.index('id="checkin"')]


def _post(client, party_url, tournament, data=None):
    return client.post(
        f'{party_url}/tournaments/{tournament.id}/late_registration',
        data=data or {},
    )


def test_switch_in_the_registration_settings_of_a_started_tournament(
    tourney_admin_client,
    party_url,
    tourney_party,
    tourney_admin,
    make_user,
    make_ticket_category,
):
    players = make_players(tourney_party, make_user, make_ticket_category, 2)
    tournament, _ = make_late_registration_tournament(
        tourney_party, tourney_admin, players, enabled=False
    )

    section = _registration_section(tourney_admin_client, party_url, tournament)
    switched_on = _post(
        tourney_admin_client,
        party_url,
        tournament,
        {'late_registration_enabled': '1'},
    )
    enabled = late_registration_queries.is_enabled(tournament.id)
    switched_off = _post(tourney_admin_client, party_url, tournament)

    assert 'data-late-registration-switch' in section
    assert 'name="late_registration_enabled"' in section
    assert switched_on.status_code == 302
    assert enabled
    assert switched_off.status_code == 302
    assert not late_registration_queries.is_enabled(tournament.id)


def test_once_drawn_the_switch_is_only_shown(
    tourney_admin_client,
    party_url,
    tourney_party,
    tourney_admin,
    make_user,
    make_ticket_category,
):
    players = make_players(tourney_party, make_user, make_ticket_category, 2)
    tournament, stage = make_late_registration_tournament(
        tourney_party, tourney_admin, players
    )
    _generate_matches(tourney_party.id, tournament.id, stage.id, tourney_admin)

    section = _registration_section(tourney_admin_client, party_url, tournament)

    assert 'data-late-registration-switch' not in section
    assert 'data-late-registration-state' in section


def test_viewers_may_not_switch(
    tourney_viewer_client,
    party_url,
    tourney_party,
    tourney_admin,
    make_user,
    make_ticket_category,
):
    players = make_players(tourney_party, make_user, make_ticket_category, 2)
    tournament, _ = make_late_registration_tournament(
        tourney_party, tourney_admin, players, enabled=False
    )

    response = _post(
        tourney_viewer_client,
        party_url,
        tournament,
        {'late_registration_enabled': '1'},
    )

    assert response.status_code == 403
    assert not late_registration_queries.is_enabled(tournament.id)


def test_participants_tab_offers_to_add_after_the_start(
    tourney_admin_client,
    party_url,
    tourney_party,
    tourney_admin,
    make_user,
    make_ticket_category,
):
    players = make_players(tourney_party, make_user, make_ticket_category, 4)
    switched_on, _ = make_late_registration_tournament(
        tourney_party, tourney_admin, players[:2]
    )
    switched_off, _ = make_late_registration_tournament(
        tourney_party, tourney_admin, players[2:], enabled=False
    )

    def participants_tab(tournament) -> str:
        return tourney_admin_client.get(
            f'{party_url}/tournaments/{tournament.id}?tab=participants'
        ).get_data(as_text=True)

    add_url = '/participants/add'
    assert add_url in participants_tab(switched_on)
    assert add_url not in participants_tab(switched_off)
