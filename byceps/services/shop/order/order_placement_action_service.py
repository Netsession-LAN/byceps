"""
byceps.services.shop.order.order_placement_action_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Order actions that take effect as soon as the order is placed

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import order_action_service
from .errors import OrderActionFailedError
from .models.order import Order


def execute_actions_on_placement(
    order: Order, initiator: User
) -> Result[None, OrderActionFailedError]:
    """Execute the actions, based on product type, that take effect as
    soon as the order is placed.
    """
    for line_item in order.line_items:
        procedure = order_action_service.find_procedure_for_product_type(
            line_item.product_type
        )
        if procedure:
            result = procedure.on_placement(order, line_item, initiator, {})
            if result.is_err():
                return Err(result.unwrap_err())

    return Ok(None)
