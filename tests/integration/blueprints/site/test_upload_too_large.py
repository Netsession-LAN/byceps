"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest


BASE_URL = 'http://www.acmecon.test'

FORM_URL = f'{BASE_URL}/authentication/log_in'


@pytest.fixture()
def client(site_app, site):
    return site_app.test_client()


def post_too_large(client, headers=None):
    max_size = client.application.config['MAX_CONTENT_LENGTH']
    data = {'username': 'x' * (max_size + 1)}
    return client.post(FORM_URL, data=data, headers=headers or {})


def test_too_large_upload_redirects_back_to_form(client):
    response = post_too_large(client, headers={'Referer': FORM_URL})

    assert response.status_code == 302
    assert response.location == '/authentication/log_in'

    with client.session_transaction() as session:
        flashes = session['_flashes']
    assert len(flashes) == 1
    _, flash_message = flashes[0]
    assert flash_message['category'] == 'danger'
    assert flash_message['text'].startswith(
        'Die hochgeladenen Daten sind zu groß.'
    )


def test_too_large_upload_without_referrer_shows_error_page(client):
    response = post_too_large(client)

    assert response.status_code == 413
    assert 'Die hochgeladenen Daten sind zu groß.' in response.get_data(
        as_text=True
    )


def test_too_large_upload_ignores_referrer_on_other_host(client):
    response = post_too_large(
        client, headers={'Referer': 'https://evil.example/form'}
    )

    # Never redirect to another host. (Another check may refuse such a
    # cross-site request even before the size is checked.)
    assert response.status_code != 302
    assert response.location is None
