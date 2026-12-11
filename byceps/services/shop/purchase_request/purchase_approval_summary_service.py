"""
byceps.services.shop.purchase_request.purchase_approval_summary_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Figures on the requests for products that require approval

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.shop.order.dbmodels.order import DbLineItem, DbOrder
from byceps.services.shop.product import product_service
from byceps.services.shop.product.models import ProductID
from byceps.services.shop.shop.models import ShopID

from . import purchase_approval_service
from .dbmodels import DbPurchaseRequest
from .models import (
    PurchaseApproval,
    PurchaseApprovalSummary,
    PurchaseRequestState,
)


def get_summaries_for_shop(shop_id: ShopID) -> list[PurchaseApprovalSummary]:
    """Return figures for each of the shop's products that require
    approval.
    """
    approvals = purchase_approval_service.get_approvals_for_shop(shop_id)

    return [_get_summary(approval) for approval in approvals]


def _get_summary(approval: PurchaseApproval) -> PurchaseApprovalSummary:
    product = product_service.get_product(approval.product_id)

    return PurchaseApprovalSummary(
        approval=approval,
        product=product,
        open=_count_requests(product.id, PurchaseRequestState.open),
        accepted=_count_requests(product.id, PurchaseRequestState.accepted),
        ordered=_count_accepted_requests_with_order(product.id),
    )


def _count_requests(product_id: ProductID, state: PurchaseRequestState) -> int:
    return (
        db.session.scalar(
            select(db.func.count(DbPurchaseRequest.id)).filter_by(
                product_id=product_id, _state=state.name
            )
        )
        or 0
    )


def _count_accepted_requests_with_order(product_id: ProductID) -> int:
    """Count the users with an accepted request who have ordered the
    product (excluding canceled orders).
    """
    ordering_user_ids = (
        select(DbOrder.placed_by_id)
        .join(DbLineItem)
        .filter(DbLineItem.product_id == product_id)
        .filter(DbOrder._payment_state.in_(('open', 'paid')))
    )

    return (
        db.session.scalar(
            select(db.func.count(DbPurchaseRequest.id))
            .filter_by(
                product_id=product_id,
                _state=PurchaseRequestState.accepted.name,
            )
            .filter(DbPurchaseRequest.user_id.in_(ordering_user_ids))
        )
        or 0
    )
