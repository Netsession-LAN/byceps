"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import dataclasses
from datetime import datetime
from uuid import UUID

from flask_babel import force_locale
import pytest

from byceps.services.shop.product.models import ProductID
from byceps.services.shop.purchase_request import (
    purchase_request_email_service as email_service,
    purchase_request_notification_service as notification_service,
)
from byceps.services.shop.purchase_request.models import (
    PurchaseRequest,
    PurchaseRequestID,
    PurchaseRequestState,
)
from byceps.services.shop.shop.models import ShopID
from byceps.services.user.models import UserID


URL = 'https://acme.test/shop/purchase_requests/for_product/123'

REQUEST = PurchaseRequest(
    id=PurchaseRequestID(UUID('00000000-0000-0000-0000-000000000001')),
    created_at=datetime(2026, 12, 11, 17, 30),
    shop_id=ShopID('acme-shop'),
    product_id=ProductID(UUID('00000000-0000-0000-0000-000000000002')),
    site_id=None,
    user_id=UserID(UUID('00000000-0000-0000-0000-000000000003')),
    state=PurchaseRequestState.open,
    full_name='Jane Doe',
    reference='ACME Club',
    message='Please let me play.',
    decided_at=None,
    decided_by_id=None,
    decision_note=None,
)


@pytest.mark.parametrize(
    ('locale', 'expected_subject', 'expected_body'),
    [
        (
            'en',
            '\u2705 Your purchase request for "Player ticket" has been accepted.',
            'your request to buy "Player ticket" has been accepted. '
            'You can buy the product now.\n\n' + URL,
        ),
        (
            'de',
            '\u2705 Deine Kaufanfrage für "Player ticket" wurde angenommen.',
            'deine Anfrage für "Player ticket" wurde angenommen. '
            'Du kannst das Produkt jetzt kaufen.\n\n' + URL,
        ),
    ],
)
def test_accepted_text(app, locale, expected_subject, expected_body):
    with force_locale(locale):
        actual = email_service.assemble_text_for_accepted_request(
            REQUEST, 'Player ticket', URL
        )

    assert actual.subject == expected_subject
    assert actual.body_main_part == expected_body


def test_accepted_text_without_url(app):
    with force_locale('en'):
        actual = email_service.assemble_text_for_accepted_request(
            REQUEST, 'Player ticket', None
        )

    assert URL not in actual.body_main_part


@pytest.mark.parametrize(
    ('locale', 'expected_subject', 'expected_body'),
    [
        (
            'en',
            'Your purchase request for "Player ticket" has been denied.',
            (
                'unfortunately, your request to buy "Player ticket" has been '
                'denied.\n\nAll places are taken.'
            ),
        ),
        (
            'de',
            'Deine Kaufanfrage für "Player ticket" wurde abgelehnt.',
            (
                'deine Anfrage für "Player ticket" wurde leider abgelehnt.'
                '\n\nAll places are taken.'
            ),
        ),
    ],
)
def test_denied_text(app, locale, expected_subject, expected_body):
    request = dataclasses.replace(
        REQUEST,
        state=PurchaseRequestState.denied,
        decision_note='All places are taken.',
    )

    with force_locale(locale):
        actual = email_service.assemble_text_for_denied_request(
            request, 'Player ticket', URL
        )

    assert actual.subject == expected_subject
    assert actual.body_main_part == expected_body


def test_denied_text_without_note(app):
    with force_locale('en'):
        actual = email_service.assemble_text_for_denied_request(
            REQUEST, 'Player ticket', URL
        )

    assert actual.body_main_part == (
        'unfortunately, your request to buy "Player ticket" has been denied.'
    )


def test_new_request_text(app):
    with force_locale('en'):
        actual = notification_service.assemble_text_for_new_request(
            REQUEST, 'Player ticket', 'Janey'
        )

    assert actual.subject == 'New purchase request for "Player ticket"'
    assert actual.body_main_part.startswith(
        'Janey has requested to buy "Player ticket" on '
    )
    assert (
        'Name: Jane Doe\nReference: ACME Club\nMessage:\nPlease let me play.'
        in actual.body_main_part
    )
    assert actual.body_main_part.endswith('under "Purchase requests".')
