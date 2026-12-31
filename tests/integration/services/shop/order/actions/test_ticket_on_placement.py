"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from unittest.mock import patch

import pytest

from byceps.services.shop.cart.models import Cart
from byceps.services.shop.order import order_command_service, order_service
from byceps.services.shop.order.blueprints.site import service
from byceps.services.shop.order.models.order import Order, PaymentState
from byceps.services.shop.product import (
    product_ticket_issuance_service,
)
from byceps.services.shop.product.models import Product
from byceps.services.ticketing.models.ticket import TicketCategory

from tests.helpers.shop import create_product, create_ticket_product

from .helpers import get_tickets_for_order, mark_order_as_paid


TICKET_QUANTITY = 3


@pytest.fixture()
def product(shop, ticket_category: TicketCategory) -> Product:
    return create_ticket_product(shop.id, ticket_category.id)


@pytest.fixture()
def product_issued_on_order(product: Product) -> Product:
    return product_ticket_issuance_service.set_tickets_issued_on_order(
        product.id, True
    )


@patch('byceps.services.ticketing.signals.tickets_sold.send')
def test_tickets_are_issued_on_placement(
    tickets_sold_signal_send_mock,
    product_issued_on_order: Product,
    storefront,
    orderer,
    admin_user,
):
    order = _place_order(storefront, orderer, product_issued_on_order)

    assert order.payment_state == PaymentState.open
    tickets = get_tickets_for_order(order)
    assert len(tickets) == TICKET_QUANTITY
    assert {ticket.owned_by_id for ticket in tickets} == {orderer.user.id}
    assert tickets_sold_signal_send_mock.call_count == 1

    mark_order_as_paid(order.id, admin_user)

    assert len(get_tickets_for_order(order)) == TICKET_QUANTITY
    assert tickets_sold_signal_send_mock.call_count == 1


@patch('byceps.services.ticketing.signals.tickets_sold.send')
def test_cancellation_before_payment_revokes_tickets(
    tickets_sold_signal_send_mock,
    product_issued_on_order: Product,
    storefront,
    orderer,
    admin_user,
):
    order = _place_order(storefront, orderer, product_issued_on_order)

    order_command_service.cancel_order(
        order.id, admin_user, 'Not paid at the venue'
    ).unwrap()

    tickets = get_tickets_for_order(order)
    assert len(tickets) == TICKET_QUANTITY
    assert all(ticket.revoked for ticket in tickets)
    assert order_service.get_order(order.id).payment_state == (
        PaymentState.canceled_before_paid
    )


@patch('byceps.services.ticketing.signals.tickets_sold.send')
def test_without_setting_tickets_are_issued_on_payment(
    tickets_sold_signal_send_mock,
    product: Product,
    storefront,
    orderer,
    admin_user,
):
    assert not product_ticket_issuance_service.are_tickets_issued_on_order(
        product
    )

    order = _place_order(storefront, orderer, product)

    assert len(get_tickets_for_order(order)) == 0

    mark_order_as_paid(order.id, admin_user)

    tickets = get_tickets_for_order(order)
    assert len(tickets) == TICKET_QUANTITY
    assert not any(ticket.revoked for ticket in tickets)


def test_cancellation_before_payment_without_setting(
    product: Product, storefront, orderer, admin_user
):
    order = _place_order(storefront, orderer, product)

    order_command_service.cancel_order(order.id, admin_user, 'Changed my mind')

    assert len(get_tickets_for_order(order)) == 0


def test_setting_can_be_switched_off(product_issued_on_order: Product):
    assert product_ticket_issuance_service.are_tickets_issued_on_order(
        product_issued_on_order
    )

    product = product_ticket_issuance_service.set_tickets_issued_on_order(
        product_issued_on_order.id, False
    )

    assert not product_ticket_issuance_service.are_tickets_issued_on_order(
        product
    )
    assert 'ticket_category_id' in product.type_params


def test_setting_requires_ticket_product(shop):
    product = create_product(shop.id)

    with pytest.raises(ValueError):
        product_ticket_issuance_service.set_tickets_issued_on_order(
            product.id, True
        )

    assert not product_ticket_issuance_service.are_tickets_issued_on_order(
        product
    )


def _place_order(storefront, orderer, product) -> Order:
    cart = Cart(product.price.currency)
    cart.add_item(product, TICKET_QUANTITY)

    with (
        patch(
            'byceps.services.shop.order.blueprints.site.service.order_email_service'
        ),
        patch('byceps.services.shop.order.signals.order_placed.send'),
    ):
        return service.place_order(storefront, orderer, cart).unwrap()
