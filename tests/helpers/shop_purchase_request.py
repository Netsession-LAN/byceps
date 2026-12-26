"""
tests.helpers.shop_purchase_request
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from decimal import Decimal

from moneyed import EUR, Money

from byceps.services.shop.product import product_service
from byceps.services.shop.product.models import (
    Product,
    ProductNumber,
    ProductType,
)
from byceps.services.shop.purchase_request import purchase_approval_service
from byceps.services.shop.purchase_request.models import (
    PurchaseRequestDetails,
)
from byceps.services.shop.shop.models import ShopID

from tests.helpers import generate_token


DETAILS = PurchaseRequestDetails(
    full_name='Jane Doe', reference='ACME Club', message='Please let me in.'
)


def create_product_requiring_separate_order(
    shop_id: ShopID, *, total_quantity: int = 10
) -> Product:
    return product_service.create_product(
        shop_id,
        ProductNumber(generate_token()),
        ProductType.other,
        generate_token(),
        Money('10.00', EUR),
        Decimal('0.19'),
        total_quantity,
        1,
        False,
        separate_order_required=True,
    )


def create_product_requiring_approval(
    shop_id: ShopID, *, total_quantity: int = 10
) -> Product:
    product = create_product_requiring_separate_order(
        shop_id, total_quantity=total_quantity
    )
    purchase_approval_service.require_approval(product).unwrap()
    return product
