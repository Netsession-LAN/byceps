"""
Admin pages of the waiting list: the switch in the section
"Registration" of the settings, the list in the tab of the
participants, and letting those waiting move up.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.waitlist import waitlist_queries
from byceps.services.tournament.waitlist.signals import waitlist_released

from tests.integration.services.tournament.waitlist_helpers import (
    make_players,
    make_waitlist_tournament,
    register,
    set_limit,
    waiting_ids,
)


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'


@pytest.fixture(scope='module')
def party_url(tourney_party):
    return f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}'


def _view(client, party_url, tournament, tab):
    response = client.get(f'{party_url}/tournaments/{tournament.id}?tab={tab}')
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _post(client, party_url, tournament, path, data=None):
    return client.post(
        f'{party_url}/tournaments/{tournament.id}/waitlist{path}',
        data=data or {},
    )


def test_switch_in_the_registration_settings(
    tourney_admin_client, party_url, tourney_party, tourney_admin
):
    tournament, _ = make_waitlist_tournament(
        tourney_party, tourney_admin, enabled=False
    )

    settings = _view(tourney_admin_client, party_url, tournament, 'settings')
    registration = settings[settings.index('id="registration"') :]
    registration = registration[: registration.index('id="checkin"')]
    switched_on = _post(
        tourney_admin_client,
        party_url,
        tournament,
        '',
        {'waitlist_enabled': '1'},
    )
    enabled = waitlist_queries.is_enabled(tournament.id)
    switched_off = _post(tourney_admin_client, party_url, tournament, '')

    assert 'data-waitlist-switch' in registration
    assert 'name="waitlist_enabled"' in registration
    assert switched_on.status_code == 302
    assert enabled
    assert switched_off.status_code == 302
    assert not waitlist_queries.is_enabled(tournament.id)


def test_switched_off_the_participants_tab_shows_no_waiting_list(
    tourney_admin_client, party_url, tourney_party, tourney_admin
):
    tournament, _ = make_waitlist_tournament(
        tourney_party, tourney_admin, enabled=False
    )

    participants = _view(
        tourney_admin_client, party_url, tournament, 'participants'
    )

    assert 'data-waitlist' not in participants


def test_the_participants_tab_lists_those_waiting_and_lets_them_move_up(
    tourney_admin_client,
    party_url,
    tourney_party,
    tourney_admin,
    make_user,
    make_ticket_category,
):
    players = make_players(tourney_party, make_user, make_ticket_category, 4)
    tournament, _ = make_waitlist_tournament(tourney_party, tourney_admin)
    entered = [register(tourney_party, tournament, p).id for p in players]

    participants = _view(
        tourney_admin_client, party_url, tournament, 'participants'
    )
    waitlist = participants[participants.index('data-waitlist') :]
    set_limit(tournament.id, 3)
    promoted = _post(tourney_admin_client, party_url, tournament, '/promote')

    assert players[2].screen_name in waitlist
    assert players[3].screen_name in waitlist
    assert players[0].screen_name not in waitlist
    assert '/waitlist/promote' in waitlist
    assert promoted.status_code == 302
    assert waiting_ids(tournament) == [entered[3]]


def test_viewers_may_not_switch(
    tourney_viewer_client, party_url, tourney_party, tourney_admin
):
    tournament, _ = make_waitlist_tournament(
        tourney_party, tourney_admin, enabled=False
    )

    response = _post(
        tourney_viewer_client,
        party_url,
        tournament,
        '',
        {'waitlist_enabled': '1'},
    )

    assert response.status_code == 403
    assert not waitlist_queries.is_enabled(tournament.id)


def _listen(_sender, **_kwargs):
    # Only being connected matters: the page offers the notice then.
    pass


def test_the_release_notice_is_offered_only_if_somebody_listens(
    tourney_admin_client, party_url, tourney_party, tourney_admin, monkeypatch
):
    tournament, _ = make_waitlist_tournament(tourney_party, tourney_admin)

    # Nobody listens (whatever else is installed).
    monkeypatch.setattr(waitlist_released, 'receivers', {})
    unheard = _view(tourney_admin_client, party_url, tournament, 'settings')
    monkeypatch.undo()
    waitlist_released.connect(_listen)
    try:
        heard = _view(tourney_admin_client, party_url, tournament, 'settings')
        switched_on = _post(
            tourney_admin_client,
            party_url,
            tournament,
            '',
            {'waitlist_enabled': '1', 'waitlist_notify_released': '1'},
        )
        notified = waitlist_queries.is_release_notice_enabled(tournament.id)
        checked = _view(tourney_admin_client, party_url, tournament, 'settings')
    finally:
        waitlist_released.disconnect(_listen)

    assert 'name="waitlist_notify_released"' not in unheard
    assert 'name="waitlist_notify_released"' in heard
    assert switched_on.status_code == 302
    assert notified
    assert 'name="waitlist_notify_released" value="1" checked' in checked
