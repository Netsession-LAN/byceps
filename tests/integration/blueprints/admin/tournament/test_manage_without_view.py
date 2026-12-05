"""
An admin who may manage, but not view, tournaments gets the form back
with its errors from the coin and logo actions, not a 403 of the
overview.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .conftest import ADMIN_ACCESS


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'
MULTIPART = 'multipart/form-data'


@pytest.fixture(scope='module')
def manage_only_client(make_tourney_client):
    return make_tourney_client({ADMIN_ACCESS, 'tournament.manage'})


@pytest.mark.parametrize(
    ('path', 'data'),
    [
        ('coins', {'default_coin_amount': 'x'}),
        ('coins/adjust', {'screen_name': '', 'amount': 'x'}),
    ],
)
def test_coin_actions_show_their_errors(
    manage_only_client, tourney_party, path, data
):
    response = manage_only_client.post(
        f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}/{path}', data=data
    )

    assert response.status_code == 200


@pytest.mark.parametrize('segment', ['sponsor', 'tournament'])
def test_logo_uploads_show_their_errors(
    manage_only_client, tourney_party, segment
):
    response = manage_only_client.post(
        f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}/logos/{segment}/upload',
        data={'label': 'No File'},
        content_type=MULTIPART,
    )

    assert response.status_code == 200
