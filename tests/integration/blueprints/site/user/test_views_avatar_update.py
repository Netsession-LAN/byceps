"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from io import BytesIO

from PIL import Image
import pytest

from tests.helpers import http_client, log_in_user


URL = 'http://www.acmecon.test/users/me/avatar'


@pytest.fixture(scope='module')
def avatar_user(make_user):
    user = make_user()
    log_in_user(user.id)
    return user


def png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new('RGB', (8, 8), 'red').save(buffer, format='PNG')
    return buffer.getvalue()


def upload(app, user, content: bytes, filename: str):
    data = {'image': (BytesIO(content), filename)}
    with http_client(app, user_id=user.id) as client:
        response = client.post(
            URL, data=data, content_type='multipart/form-data'
        )
        with client.session_transaction() as session:
            flashes = session.get('_flashes', [])
    return response, [message for _, message in flashes]


def test_valid_image(site_app, avatar_user):
    response, flashes = upload(site_app, avatar_user, png_bytes(), 'a.png')

    assert response.status_code == 302
    assert response.location == '/users/me/settings'
    assert [flash['category'] for flash in flashes] == ['success']


def test_unsupported_file_type(site_app, avatar_user):
    response, flashes = upload(site_app, avatar_user, b'%PDF-1.7', 'a.pdf')

    assert response.status_code == 302
    assert response.location == '/users/me/avatar/update'
    assert len(flashes) == 1
    assert flashes[0]['category'] == 'danger'
    assert flashes[0]['text'] == (
        'Dieser Dateityp wird nicht unterstützt. Erlaubte Typen: JPEG, PNG, WEBP'
    )


def test_broken_image(site_app, avatar_user):
    truncated_png = png_bytes()[:20]

    response, flashes = upload(site_app, avatar_user, truncated_png, 'a.png')

    assert response.status_code == 302
    assert response.location == '/users/me/avatar/update'
    assert len(flashes) == 1
    assert flashes[0]['category'] == 'danger'
    assert flashes[0]['text'].startswith(
        'Das Bild konnte nicht gelesen werden.'
    )
