"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest


BASE_URL = 'http://www.acmecon.test'

URL = f'{BASE_URL}/authentication/log_in'


@pytest.fixture()
def client(site_app, site):
    return site_app.test_client()


def test_post_from_foreign_origin_is_refused(client):
    response = client.post(URL, headers={'Origin': 'https://evil.example'})

    assert response.status_code == 403


def test_post_from_own_origin_passes_the_check(client):
    response = client.post(URL, headers={'Origin': BASE_URL})

    # Refused by the login itself (no credentials), not by the check.
    assert response.status_code == 401
