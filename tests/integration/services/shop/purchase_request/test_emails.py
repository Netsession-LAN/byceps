"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from unittest.mock import patch

from byceps.services.shop.purchase_request import (
    purchase_approval_service,
    purchase_request_decision_service,
    purchase_request_email_service,
    purchase_request_notification_service,
    purchase_request_service,
)
from byceps.services.site.models import SiteID

from tests.helpers import create_site
from tests.helpers.shop_purchase_request import (
    create_product_requiring_approval,
    DETAILS,
)


ENQUEUE = 'byceps.services.email.email_service.enqueue_message'


@patch(ENQUEUE)
def test_new_request_is_sent_to_notification_addresses(
    enqueue_mock, shop, make_user
):
    product = create_product_requiring_approval(shop.id)
    purchase_approval_service.update_notification_email_addresses(
        product.id, ['orga@acmecon.test', 'board@acmecon.test']
    )
    request = _create_request(product, make_user())

    purchase_request_notification_service.send_email_for_new_request(request)

    messages = [call.args[0] for call in enqueue_mock.call_args_list]
    assert [message.recipients for message in messages] == [
        ['orga@acmecon.test'],
        ['board@acmecon.test'],
    ]
    assert messages[0].sender.address == 'noreply@acmecon.test'
    assert 'ACME Club' in messages[0].body


@patch(ENQUEUE)
def test_new_request_without_notification_addresses(
    enqueue_mock, shop, make_user
):
    product = create_product_requiring_approval(shop.id)
    request = _create_request(product, make_user())

    purchase_request_notification_service.send_email_for_new_request(request)

    enqueue_mock.assert_not_called()


@patch(ENQUEUE)
def test_acceptance_email_links_to_request_page(
    enqueue_mock, shop, storefront, email_footer_snippets, make_user, admin_user
):
    site = create_site(
        SiteID('acme-purchase-request-email'),
        shop.brand_id,
        storefront_id=storefront.id,
    )
    product = create_product_requiring_approval(shop.id)
    user = make_user(email_address='requester@users.test')
    request = purchase_request_service.create_request(
        product.id, user.id, site.id, DETAILS
    ).unwrap()
    accepted = purchase_request_decision_service.accept_request(
        request.id, admin_user
    ).unwrap()

    purchase_request_email_service.send_email_for_accepted_request(accepted)

    message = enqueue_mock.call_args.args[0]
    assert message.recipients == ['requester@users.test']
    expected_url = (
        f'https://{site.server_name}/shop/purchase_requests/for_product/'
        f'{product.id}'
    )
    assert expected_url in message.body
    assert 'info@acmecon.test' in message.body


@patch(ENQUEUE)
def test_denial_email_contains_note(
    enqueue_mock, shop, email_footer_snippets, make_user, admin_user
):
    product = create_product_requiring_approval(shop.id)
    request = _create_request(product, make_user())
    denied = purchase_request_decision_service.deny_request(
        request.id, admin_user, 'All places are taken.'
    ).unwrap()

    purchase_request_email_service.send_email_for_denied_request(denied)

    message = enqueue_mock.call_args.args[0]
    assert 'All places are taken.' in message.body


@patch(ENQUEUE)
def test_email_without_footer_is_not_sent(
    enqueue_mock, shop, make_user, admin_user
):
    product = create_product_requiring_approval(shop.id)
    request = _create_request(product, make_user())

    purchase_request_email_service.send_email_for_denied_request(request)

    enqueue_mock.assert_not_called()


def _create_request(product, user):
    return purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()
