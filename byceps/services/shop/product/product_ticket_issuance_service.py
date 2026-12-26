"""
byceps.services.shop.product.product_ticket_issuance_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When the tickets of a ticket product are issued: as soon as the order
is placed, or (by default) when it is paid.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from . import product_service, product_ticket_issuance_repository
from .models import Product, ProductID, ProductType


_ISSUE_TICKETS_ON_ORDER_KEY = 'issue_tickets_on_order'


def are_tickets_issued_on_order(product: Product) -> bool:
    """Return `True` if the ticket product's tickets are issued as soon
    as the order is placed (instead of when it is paid).
    """
    return product.type_ == ProductType.ticket and bool(
        product.type_params.get(_ISSUE_TICKETS_ON_ORDER_KEY)
    )


def set_tickets_issued_on_order(
    product_id: ProductID, issued_on_order: bool
) -> Product:
    """Set whether the ticket product's tickets are issued as soon as
    the order is placed (instead of when it is paid).
    """
    product = product_service.get_product(product_id)

    if product.type_ != ProductType.ticket:
        raise ValueError('Product is not a ticket product.')

    type_params = dict(product.type_params)
    if issued_on_order:
        type_params[_ISSUE_TICKETS_ON_ORDER_KEY] = 1
    else:
        type_params.pop(_ISSUE_TICKETS_ON_ORDER_KEY, None)

    product_ticket_issuance_repository.update_type_params(
        product.id, type_params
    )

    return product_service.get_product(product.id)
