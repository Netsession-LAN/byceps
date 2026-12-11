"""
byceps.services.shop.order.order_checkout_approval
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Refuse orders for products that require approval unless the orderer's
request has been accepted.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections.abc import Callable
from functools import wraps
from typing import Concatenate

import structlog

from byceps.services.shop.cart.models import Cart
from byceps.services.shop.purchase_request import purchase_request_service
from byceps.services.shop.storefront.models import Storefront
from byceps.util.result import Err, Result

from .models.order import Orderer


log = structlog.get_logger()


def purchase_approval_required[**P, T](
    place_order: Callable[
        Concatenate[Storefront, Orderer, Cart, P], Result[T, None]
    ],
) -> Callable[Concatenate[Storefront, Orderer, Cart, P], Result[T, None]]:
    """Refuse to place the order if the cart contains a product that
    requires approval and the orderer's request has not been accepted.
    """

    @wraps(place_order)
    def wrapper(
        storefront: Storefront,
        orderer: Orderer,
        cart: Cart,
        /,
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> Result[T, None]:
        if not _is_purchase_allowed(orderer, cart):
            log.error('Order placement failed', error_message='Not approved')
            return Err(None)

        return place_order(storefront, orderer, cart, *args, **kwargs)

    return wrapper


def _is_purchase_allowed(orderer: Orderer, cart: Cart) -> bool:
    product_ids = {item.product.id for item in cart.get_items()}
    return purchase_request_service.is_purchase_allowed(
        orderer.user.id, product_ids
    )
