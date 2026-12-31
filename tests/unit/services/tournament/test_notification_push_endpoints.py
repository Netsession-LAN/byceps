"""
Browser push endpoints are restricted to known push services
(security fixes from the tournament QA run, 2026-11-04).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.notifications.browser_push_endpoint import (
    is_allowed_push_endpoint,
    validate_push_subscription,
)


@pytest.mark.parametrize(
    'endpoint',
    [
        'https://fcm.googleapis.com/fcm/send/abc',
        'https://updates.push.services.mozilla.com/wpush/v2/abc',
        'https://web.push.apple.com/abc',
        'https://db5p.notify.windows.com/w/?token=abc',
    ],
)
def test_known_push_services_are_allowed(endpoint):
    assert is_allowed_push_endpoint(endpoint)


@pytest.mark.parametrize(
    'endpoint',
    [
        'javascript:alert(1)',
        'http://fcm.googleapis.com/fcm/send/abc',
        'https://db:5432/',
        'https://127.0.0.1/x',
        'https://evil.example/fcm.googleapis.com',
        'https://fcm.googleapis.com.evil.example/x',
        'https://fcm.googleapis.com:8443/x',
    ],
)
def test_other_push_endpoints_are_rejected(endpoint):
    assert not is_allowed_push_endpoint(endpoint)
    assert validate_push_subscription(endpoint, 'key', 'auth') is not None


def test_incomplete_push_subscription_is_rejected():
    assert validate_push_subscription('', 'key', 'auth') is not None
