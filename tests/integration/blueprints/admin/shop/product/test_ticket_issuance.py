"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.shop.product import (
    product_service,
    product_ticket_issuance_service,
)

from tests.helpers import generate_token, log_in_user
from tests.helpers.shop import create_product, create_ticket_product


BASE_URL = 'http://admin.acmecon.test'


@pytest.fixture(scope='module')
def product_admin_client(make_admin, make_client, admin_app):
    admin = make_admin(
        {'admin.access', 'shop_product.administrate', 'shop_product.view'}
    )
    log_in_user(admin.id)
    return make_client(admin_app, user_id=admin.id)


@pytest.fixture(scope='module')
def product_viewer_client(make_admin, make_client, admin_app):
    admin = make_admin({'admin.access', 'shop_product.view'})
    log_in_user(admin.id)
    return make_client(admin_app, user_id=admin.id)


@pytest.fixture()
def product(shop, make_ticket_category, party):
    category = make_ticket_category(party.id, 'Player-' + generate_token())
    return create_ticket_product(shop.id, category.id)


def test_view_shows_ticket_issuance(product_admin_client, product):
    response = product_admin_client.get(
        f'{BASE_URL}/shop/products/{product.id}'
    )

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'bei der Bezahlung' in body
    assert 'name="issue_tickets_on_order"' in body


def test_update_ticket_issuance(product_admin_client, product):
    url = _url(product)

    response = product_admin_client.post(
        url, data={'issue_tickets_on_order': 'y'}
    )

    assert response.status_code == 302
    assert product_ticket_issuance_service.are_tickets_issued_on_order(
        product_service.get_product(product.id)
    )

    response = product_admin_client.get(
        f'{BASE_URL}/shop/products/{product.id}'
    )
    assert 'bei der Bestellung' in response.get_data(as_text=True)

    response = product_admin_client.post(url, data={})

    assert response.status_code == 302
    assert not product_ticket_issuance_service.are_tickets_issued_on_order(
        product_service.get_product(product.id)
    )


def test_update_ticket_issuance_requires_permission(
    product_viewer_client, product
):
    response = product_viewer_client.post(
        _url(product), data={'issue_tickets_on_order': 'y'}
    )

    assert response.status_code == 403


def test_update_ticket_issuance_for_other_product(product_admin_client, shop):
    other_product = create_product(shop.id)

    response = product_admin_client.post(
        _url(other_product), data={'issue_tickets_on_order': 'y'}
    )

    assert response.status_code == 404


def _url(product) -> str:
    return f'{BASE_URL}/shop/products/{product.id}/ticket_issuance'
