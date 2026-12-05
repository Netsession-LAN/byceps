"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.util import upload_size


@pytest.fixture(autouse=True)
def locale(app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOCALE', 'en')


@pytest.mark.parametrize(
    ('size_in_bytes', 'expected'),
    [
        (4_000_000, '3.8 MB'),
        (10 * 1024 * 1024, '10 MB'),
        (1536 * 1024, '1.5 MB'),
    ],
)
def test_format_size(app, size_in_bytes, expected):
    with app.test_request_context():
        assert upload_size.format_size(size_in_bytes) == expected


def test_message_names_the_limit(app, monkeypatch):
    monkeypatch.setitem(app.config, 'MAX_CONTENT_LENGTH', 10 * 1024 * 1024)

    with app.test_request_context():
        message = upload_size.get_upload_too_large_message()

    assert message == (
        'The uploaded data is too large. At most 10 MB are allowed.'
    )


def test_message_without_limit(app, monkeypatch):
    monkeypatch.setitem(app.config, 'MAX_CONTENT_LENGTH', None)

    with app.test_request_context():
        message = upload_size.get_upload_too_large_message()

    assert message == 'The uploaded data is too large.'


@pytest.mark.parametrize(
    ('referrer', 'expected'),
    [
        (None, None),
        ('http://example.test/users/create', '/users/create'),
        ('http://example.test/shop?page=2', '/shop?page=2'),
        ('http://example.test', '/'),
        ('http://other.test/users/create', None),
    ],
)
def test_get_same_host_referrer_path(app, referrer, expected):
    headers = {'Referer': referrer} if referrer else {}

    with app.test_request_context(
        base_url='http://example.test', headers=headers
    ):
        assert upload_size.get_same_host_referrer_path() == expected
