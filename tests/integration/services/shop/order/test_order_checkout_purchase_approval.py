"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.shop.cart.models import Cart
from byceps.services.shop.order import order_checkout_service
from byceps.services.shop.product import product_service
from byceps.services.shop.purchase_request import (
    purchase_request_decision_service,
    purchase_request_service,
)

from tests.helpers.shop_purchase_request import (
    create_product_requiring_approval,
    DETAILS,
)


def test_order_without_accepted_request_is_refused(
    shop, storefront, make_user, make_orderer
):
    product = create_product_requiring_approval(shop.id)
    user = make_user()
    purchase_request_service.create_request(product.id, user.id, None, DETAILS)

    result = _place_order(shop, storefront, make_orderer(user), [product])

    assert result.is_err()
    assert product_service.get_product(product.id).quantity == 10


def test_order_with_accepted_request_is_placed(
    shop, storefront, make_user, make_orderer, admin_user
):
    product = create_product_requiring_approval(shop.id)
    user = make_user()
    request = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()
    purchase_request_decision_service.accept_request(request.id, admin_user)

    result = _place_order(shop, storefront, make_orderer(user), [product])

    order, _ = result.unwrap()
    assert order.line_items[0].product_id == product.id


def test_mixed_cart_without_accepted_request_is_refused(
    shop, storefront, make_product, make_user, make_orderer
):
    product = create_product_requiring_approval(shop.id)
    other_product = make_product(shop.id)
    user = make_user()

    result = _place_order(
        shop, storefront, make_orderer(user), [other_product, product]
    )

    assert result.is_err()


def test_other_products_are_unaffected(
    shop, storefront, make_product, make_user, make_orderer
):
    create_product_requiring_approval(shop.id)
    other_product = make_product(shop.id)
    user = make_user()

    result = _place_order(shop, storefront, make_orderer(user), [other_product])

    assert result.is_ok()


def _place_order(shop, storefront, orderer, products):
    cart = Cart(shop.currency)
    for product in products:
        cart.add_item(product, 1)

    return order_checkout_service.place_order(storefront, orderer, cart)
