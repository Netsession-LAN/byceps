"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from unittest.mock import patch

import pytest

from byceps.byceps_app import BycepsApp
from byceps.services.shop.order import order_service
from byceps.services.shop.product.models import Product
from byceps.services.shop.purchase_request import (
    purchase_request_decision_service,
    purchase_request_service,
)
from byceps.services.shop.purchase_request.models import PurchaseRequestState
from byceps.services.shop.shop.models import Shop
from byceps.services.shop.storefront.models import Storefront
from byceps.services.site.models import Site, SiteID

from tests.helpers import create_site, http_client, log_in_user
from tests.helpers.shop_purchase_request import (
    create_product_requiring_approval,
    DETAILS,
)


SERVER_NAME = 'site-for-purchase-requests.acmecon.test'

BASE_URL = f'http://{SERVER_NAME}'

ORDER_FORM_DATA = {
    'first_name': 'Jane',
    'last_name': 'Doe',
    'country': 'State of Mind',
    'postal_code': '31337',
    'city': 'Atrocity',
    'street': 'L33t Street 101',
}


@pytest.fixture(scope='module')
def shop(make_brand, make_shop) -> Shop:
    return make_shop(make_brand())


@pytest.fixture(scope='module')
def storefront(
    shop: Shop, make_order_number_sequence, make_storefront
) -> Storefront:
    order_number_sequence = make_order_number_sequence(shop.id)
    return make_storefront(shop.id, order_number_sequence.id)


@pytest.fixture(scope='module')
def site(make_brand, storefront: Storefront) -> Site:
    return create_site(
        SiteID('acmecon-purchase-request-site'),
        make_brand().id,
        storefront_id=storefront.id,
    )


@pytest.fixture(scope='module')
def site_app(site: Site, make_site_app):
    app = make_site_app(SERVER_NAME, site.id)
    with app.app_context():
        yield app


@pytest.fixture()
def product(site_app: BycepsApp, shop: Shop) -> Product:
    return create_product_requiring_approval(shop.id)


@pytest.fixture()
def requester(make_user):
    user = make_user()
    log_in_user(user.id)
    return user


def test_view_requires_login(site_app, product):
    with http_client(site_app) as client:
        response = client.get(_url(product))

    assert response.status_code == 302
    assert 'log_in' in response.location


def test_view_for_product_without_approval(
    site_app, shop, make_product, requester
):
    other_product = make_product(shop.id)

    response = _get(site_app, requester, _url(other_product))

    assert response.status_code == 404


def test_view_shows_form(site_app, product, requester):
    response = _get(site_app, requester, _url(product))

    assert response.status_code == 200
    assert 'name="reference"' in response.get_data(as_text=True)


def test_create_with_missing_fields(site_app, product, requester):
    form_data = {'full_name': 'Jane Doe', 'reference': ' ', 'message': ''}

    response = _post(site_app, requester, _url(product), form_data)

    assert response.status_code == 200
    assert _find_request(requester, product) is None


@patch(
    'byceps.services.shop.purchase_request.blueprints.site.views'
    '.purchase_request_notification_service'
)
def test_create_and_withdraw(notification_mock, site_app, product, requester):
    form_data = {
        'full_name': 'Jane Doe',
        'reference': 'ACME Club',
        'message': 'Please let me in.',
    }

    response = _post(site_app, requester, _url(product), form_data)

    assert response.status_code == 302
    request = _find_request(requester, product)
    assert request is not None
    assert request.state == PurchaseRequestState.open
    assert request.reference == 'ACME Club'
    notification_mock.send_email_for_new_request.assert_called_once_with(
        request
    )

    response = _get(site_app, requester, _url(product))
    assert 'Anfrage zurückziehen' in response.get_data(as_text=True)

    response = _post(site_app, requester, _url(product) + '/withdraw', {})

    assert response.status_code == 302
    request = _find_request(requester, product)
    assert request.state == PurchaseRequestState.withdrawn


def test_withdraw_without_request(site_app, product, requester):
    response = _post(site_app, requester, _url(product) + '/withdraw', {})

    assert response.status_code == 404


def test_view_denied_request_shows_note(
    site_app, product, requester, admin_user
):
    request = _create_request(requester, product)
    purchase_request_decision_service.deny_request(
        request.id, admin_user, 'All places are taken.'
    )

    response = _get(site_app, requester, _url(product))

    assert 'All places are taken.' in response.get_data(as_text=True)


def test_order_single_requires_accepted_request(site_app, product, requester):
    order_url = f'{BASE_URL}/shop/order_single/{product.id}'

    response = _get(site_app, requester, order_url)
    assert response.status_code == 302
    assert (
        response.location == f'/shop/purchase_requests/for_product/{product.id}'
    )

    response = _post(site_app, requester, order_url, ORDER_FORM_DATA)
    assert response.status_code == 302
    assert (
        response.location == f'/shop/purchase_requests/for_product/{product.id}'
    )
    assert not order_service.has_user_ordered_product(requester.id, product.id)


@patch('byceps.services.shop.order.signals.order_placed.send')
@patch('byceps.services.shop.order.blueprints.site.service.order_email_service')
def test_order_single_with_accepted_request(
    order_email_service_mock,
    order_placed_mock,
    site_app,
    product,
    requester,
    admin_user,
):
    request = _create_request(requester, product)
    purchase_request_decision_service.accept_request(request.id, admin_user)

    response = _get(site_app, requester, _url(product))
    assert 'Jetzt kaufen' in response.get_data(as_text=True)

    order_url = f'{BASE_URL}/shop/order_single/{product.id}'
    response = _get(site_app, requester, order_url)
    assert response.status_code == 200

    response = _post(site_app, requester, order_url, ORDER_FORM_DATA)

    assert response.status_code == 302
    assert response.location.startswith('/shop/orders/')
    assert order_service.has_user_ordered_product(requester.id, product.id)

    response = _get(site_app, requester, _url(product))
    assert 'du hast das Produkt bestellt' in response.get_data(as_text=True)


# helpers


def _url(product: Product) -> str:
    return f'{BASE_URL}/shop/purchase_requests/for_product/{product.id}'


def _get(app, user, url):
    with http_client(app, user_id=user.id) as client:
        return client.get(url)


def _post(app, user, url, data):
    with http_client(app, user_id=user.id) as client:
        return client.post(url, data=data)


def _create_request(user, product):
    return purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()


def _find_request(user, product):
    return purchase_request_service.find_request_for_user_and_product(
        user.id, product.id
    )
