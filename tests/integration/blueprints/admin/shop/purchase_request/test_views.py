"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from unittest.mock import patch

import pytest

from byceps.services.shop.purchase_request import (
    purchase_approval_service,
    purchase_request_decision_service,
    purchase_request_service,
)
from byceps.services.shop.purchase_request.models import PurchaseRequestState

from tests.helpers import log_in_user
from tests.helpers.shop_purchase_request import (
    create_product_requiring_approval,
    create_product_requiring_separate_order,
    DETAILS,
)


BASE_URL = 'http://admin.acmecon.test'

EMAIL_SERVICE = (
    'byceps.services.shop.purchase_request.blueprints.admin.views'
    '.purchase_request_email_service'
)


def _make_client_for(make_admin, make_client, admin_app, permission_ids):
    admin = make_admin({'admin.access', *permission_ids})
    log_in_user(admin.id)
    return make_client(admin_app, user_id=admin.id)


@pytest.fixture(scope='module')
def client_without_permission(make_admin, make_client, admin_app):
    return _make_client_for(make_admin, make_client, admin_app, set())


@pytest.fixture(scope='module')
def viewer_client(make_admin, make_client, admin_app):
    return _make_client_for(
        make_admin, make_client, admin_app, {'shop_purchase_request.view'}
    )


@pytest.fixture(scope='module')
def decider_client(make_admin, make_client, admin_app):
    return _make_client_for(
        make_admin,
        make_client,
        admin_app,
        {'shop_purchase_request.view', 'shop_purchase_request.decide'},
    )


@pytest.fixture(scope='module')
def product_admin_client(make_admin, make_client, admin_app):
    return _make_client_for(
        make_admin,
        make_client,
        admin_app,
        {
            'shop.view',
            'shop_product.administrate',
            'shop_purchase_request.view',
        },
    )


@pytest.fixture()
def product(shop):
    return create_product_requiring_approval(shop.id)


@pytest.fixture()
def purchase_request(product, make_user):
    user = make_user()
    return purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()


def test_index_requires_permission(client_without_permission, shop):
    response = client_without_permission.get(_index_url(shop))

    assert response.status_code == 403


def test_index_for_viewer(viewer_client, shop, purchase_request):
    response = viewer_client.get(_index_url(shop))

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'ACME Club' in body
    assert '/accept' not in body


def test_index_for_decider_with_filters(decider_client, shop, purchase_request):
    response = decider_client.get(
        _index_url(shop),
        query_string={
            'state': 'open',
            'product_id': str(purchase_request.product_id),
        },
    )

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'ACME Club' in body
    assert '/accept' in body

    response = decider_client.get(
        _index_url(shop), query_string={'state': 'denied'}
    )

    assert 'ACME Club' not in response.get_data(as_text=True)


def test_index_for_unknown_shop(viewer_client):
    response = viewer_client.get(
        f'{BASE_URL}/shop/purchase_requests/for_shop/unknown'
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    'action', ['accept', 'deny', 'reopen', 'delete'], ids=str
)
def test_decisions_require_permission(viewer_client, purchase_request, action):
    response = viewer_client.post(_request_url(purchase_request, action))

    assert response.status_code == 403
    assert _get_state(purchase_request) == PurchaseRequestState.open


@patch(EMAIL_SERVICE)
def test_accept(email_service_mock, decider_client, purchase_request):
    response = decider_client.post(_request_url(purchase_request, 'accept'))

    assert response.status_code == 302
    assert _get_state(purchase_request) == PurchaseRequestState.accepted
    email_service_mock.send_email_for_accepted_request.assert_called_once()

    response = decider_client.post(_request_url(purchase_request, 'accept'))

    assert response.status_code == 302
    assert _get_state(purchase_request) == PurchaseRequestState.accepted


def test_deny_form(decider_client, purchase_request):
    response = decider_client.get(_request_url(purchase_request, 'deny'))

    assert response.status_code == 200


@pytest.mark.parametrize(
    ('note', 'expected_note'),
    [
        ('All places are taken.', 'All places are taken.'),
        ('', None),
    ],
)
@patch(EMAIL_SERVICE)
def test_deny(
    email_service_mock, decider_client, purchase_request, note, expected_note
):
    response = decider_client.post(
        _request_url(purchase_request, 'deny'), data={'note': note}
    )

    assert response.status_code == 302
    request = purchase_request_service.get_request(purchase_request.id)
    assert request.state == PurchaseRequestState.denied
    assert request.decision_note == expected_note
    email_service_mock.send_email_for_denied_request.assert_called_once_with(
        request
    )


def test_deny_with_too_long_note(decider_client, purchase_request):
    response = decider_client.post(
        _request_url(purchase_request, 'deny'), data={'note': 'x' * 2001}
    )

    assert response.status_code == 200
    assert _get_state(purchase_request) == PurchaseRequestState.open


def test_reopen_and_delete(decider_client, purchase_request, admin_user):
    response = decider_client.post(_request_url(purchase_request, 'reopen'))
    assert response.status_code == 302
    assert _get_state(purchase_request) == PurchaseRequestState.open

    purchase_request_decision_service.accept_request(
        purchase_request.id, admin_user
    )

    response = decider_client.post(_request_url(purchase_request, 'delete'))
    assert response.status_code == 302
    assert _get_state(purchase_request) == PurchaseRequestState.accepted

    response = decider_client.post(_request_url(purchase_request, 'reopen'))
    assert response.status_code == 302
    assert _get_state(purchase_request) == PurchaseRequestState.open

    response = decider_client.post(_request_url(purchase_request, 'delete'))
    assert response.status_code == 302
    assert purchase_request_service.find_request(purchase_request.id) is None


def test_decision_on_unknown_request(decider_client):
    response = decider_client.post(
        f'{BASE_URL}/shop/purchase_requests/'
        '00000000-0000-0000-0000-000000000000/accept'
    )

    assert response.status_code == 404


def test_create_and_remove_approval(product_admin_client, decider_client, shop):
    product = create_product_requiring_separate_order(shop.id)
    url = f'{BASE_URL}/shop/purchase_requests/approvals/for_shop/{shop.id}'

    response = decider_client.get(url + '/create')
    assert response.status_code == 403

    response = product_admin_client.get(url + '/create')
    assert response.status_code == 200
    assert str(product.id) in response.get_data(as_text=True)

    response = product_admin_client.post(url, data={'product_id': 'invalid'})
    assert response.status_code == 200
    assert purchase_approval_service.find_approval(product.id) is None

    response = product_admin_client.post(
        url, data={'product_id': str(product.id)}
    )
    assert response.status_code == 302
    assert purchase_approval_service.find_approval(product.id) is not None

    response = product_admin_client.get(_index_url(shop))
    assert 'Keine Freigabe mehr verlangen' in response.get_data(as_text=True)

    remove_url = (
        f'{BASE_URL}/shop/purchase_requests/approvals/{product.id}/remove'
    )
    response = product_admin_client.post(remove_url)
    assert response.status_code == 302
    assert purchase_approval_service.find_approval(product.id) is None

    response = product_admin_client.post(remove_url)
    assert response.status_code == 404


def test_dashboard_shows_open_requests(
    product_admin_client, make_brand, make_shop, shop, purchase_request
):
    response = product_admin_client.get(_dashboard_url(shop))
    body = response.get_data(as_text=True)
    assert f'for_shop/{shop.id}?state=open' in body
    assert '&lt;br&gt;' not in body
    assert '&lt;span' not in body

    other_shop = make_shop(make_brand())
    response = product_admin_client.get(_dashboard_url(other_shop))
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert f'for_shop/{other_shop.id}?state=open' not in body


# helpers


def _index_url(shop) -> str:
    return f'{BASE_URL}/shop/purchase_requests/for_shop/{shop.id}'


def _dashboard_url(shop) -> str:
    return f'{BASE_URL}/shop/shop/shops/{shop.id}/dashboard'


def _request_url(purchase_request, action: str) -> str:
    return f'{BASE_URL}/shop/purchase_requests/{purchase_request.id}/{action}'


def _get_state(purchase_request):
    return purchase_request_service.get_request(purchase_request.id).state


def test_approval_with_notification_addresses(product_admin_client, shop):
    product = create_product_requiring_separate_order(shop.id)
    url = f'{BASE_URL}/shop/purchase_requests/approvals'

    response = product_admin_client.post(
        f'{url}/for_shop/{shop.id}',
        data={
            'product_id': str(product.id),
            'notification_email_addresses': 'orga@acmecon.test\nno-address',
        },
    )
    assert response.status_code == 200
    assert purchase_approval_service.find_approval(product.id) is None

    response = product_admin_client.post(
        f'{url}/for_shop/{shop.id}',
        data={
            'product_id': str(product.id),
            'notification_email_addresses': 'orga@acmecon.test\n',
        },
    )
    assert response.status_code == 302
    approval = purchase_approval_service.find_approval(product.id)
    assert approval.notification_email_addresses == ['orga@acmecon.test']

    response = product_admin_client.get(f'{url}/{product.id}/update')
    assert response.status_code == 200
    assert 'orga@acmecon.test' in response.get_data(as_text=True)

    response = product_admin_client.post(
        f'{url}/{product.id}',
        data={'notification_email_addresses': 'a@acmecon.test, b@acmecon.test'},
    )
    assert response.status_code == 302
    approval = purchase_approval_service.find_approval(product.id)
    assert approval.notification_email_addresses == [
        'a@acmecon.test',
        'b@acmecon.test',
    ]

    response = product_admin_client.post(
        f'{url}/{product.id}', data={'notification_email_addresses': 'nope'}
    )
    assert response.status_code == 200

    response = product_admin_client.post(
        f'{url}/{product.id}', data={'notification_email_addresses': ''}
    )
    assert response.status_code == 302
    approval = purchase_approval_service.find_approval(product.id)
    assert approval.notification_email_addresses == []
