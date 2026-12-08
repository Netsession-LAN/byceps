"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

from byceps.services.external_accounts import external_accounts_service

from tests.helpers import http_client, log_in_user


def test_profile_shows_connected_accounts(site_app, site, make_user):
    user = make_user()
    _connect(user.id, 'discord', '1234', 'discord-name')
    _connect(user.id, 'steam', '76561197960287930', 'steam-name')

    body = request_profile_body(site_app, user.id, viewer=make_user())

    assert 'discord-name' in body
    assert 'https://steamcommunity.com/profiles/76561197960287930' in body
    assert 'steam-name' in body


def test_profile_without_connected_accounts(site_app, site, make_user):
    user = make_user()

    body = request_profile_body(site_app, user.id, viewer=make_user())

    assert 'steamcommunity.com' not in body
    assert 'Keine Konten verknüpft.' in body  # site locale is German


def test_profile_hides_connected_accounts_from_guests(
    site_app, site, make_user
):
    user = make_user()
    _connect(user.id, 'discord', '1235', 'discord-name-for-users')
    _connect(user.id, 'steam', '76561197960287931', 'steam-name-for-users')

    body = request_profile_body(site_app, user.id)

    assert 'discord-name-for-users' not in body
    assert 'steamcommunity.com' not in body
    assert 'steam-name-for-users' not in body
    assert 'Keine Konten verknüpft.' not in body


# helpers


def _connect(user_id, service, external_id, external_name):
    external_accounts_service.connect_external_account(
        datetime.utcnow(),
        user_id,
        service,
        external_id=external_id,
        external_name=external_name,
    ).unwrap()


def request_profile_body(app, user_id, *, viewer=None) -> str:
    url = f'http://www.acmecon.test/users/{user_id}'

    viewer_id = viewer.id if viewer is not None else None
    if viewer_id is not None:
        log_in_user(viewer_id)

    with http_client(app, user_id=viewer_id) as client:
        response = client.get(url)

    assert response.status_code == 200
    return response.get_data(as_text=True)
