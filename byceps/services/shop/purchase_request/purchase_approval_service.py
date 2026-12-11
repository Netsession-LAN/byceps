"""
byceps.services.shop.purchase_request.purchase_approval_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Products that can only be bought after a request has been accepted

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import delete, select

from byceps.database import db
from byceps.services.shop.product.models import Product, ProductID
from byceps.services.shop.shop.models import ShopID
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbPurchaseApproval
from .models import PurchaseApproval


def require_approval(
    product: Product, notification_email_addresses: list[str] | None = None
) -> Result[PurchaseApproval, str]:
    """Allow to buy the product only after a request has been accepted.

    The product must require a separate order so that it is not offered
    in the list of products. New requests are announced to the
    notification email addresses, if any.
    """
    if not product.separate_order_required:
        return Err('separate order not required')

    if find_approval(product.id) is not None:
        return Err('approval already required')

    db_approval = DbPurchaseApproval(
        product.id,
        product.shop_id,
        datetime.utcnow(),
        notification_email_addresses or [],
    )
    db.session.add(db_approval)
    db.session.commit()

    return Ok(_db_entity_to_approval(db_approval))


def update_notification_email_addresses(
    product_id: ProductID, notification_email_addresses: list[str]
) -> PurchaseApproval:
    """Set the addresses to notify about new requests."""
    db_approval = db.session.get(DbPurchaseApproval, product_id)
    if db_approval is None:
        raise ValueError(f'Unknown purchase approval product ID "{product_id}"')

    db_approval.notification_email_addresses = notification_email_addresses
    db.session.commit()

    return _db_entity_to_approval(db_approval)


def remove_approval(product_id: ProductID) -> None:
    """Allow to buy the product without a request again."""
    db.session.execute(
        delete(DbPurchaseApproval).filter_by(product_id=product_id)
    )
    db.session.commit()


def find_approval(product_id: ProductID) -> PurchaseApproval | None:
    """Return the approval setting for the product, if required."""
    db_approval = db.session.get(DbPurchaseApproval, product_id)

    if db_approval is None:
        return None

    return _db_entity_to_approval(db_approval)


def get_approvals_for_shop(shop_id: ShopID) -> list[PurchaseApproval]:
    """Return the products of the shop that require approval."""
    db_approvals = db.session.scalars(
        select(DbPurchaseApproval)
        .filter_by(shop_id=shop_id)
        .order_by(DbPurchaseApproval.created_at)
    ).all()

    return [_db_entity_to_approval(db_approval) for db_approval in db_approvals]


def get_product_ids_requiring_approval(
    product_ids: Iterable[ProductID],
) -> set[ProductID]:
    """Return those of the products that require approval."""
    product_ids = set(product_ids)
    if not product_ids:
        return set()

    return set(
        db.session.scalars(
            select(DbPurchaseApproval.product_id).filter(
                DbPurchaseApproval.product_id.in_(product_ids)
            )
        ).all()
    )


def _db_entity_to_approval(db_approval: DbPurchaseApproval) -> PurchaseApproval:
    return PurchaseApproval(
        product_id=db_approval.product_id,
        shop_id=db_approval.shop_id,
        created_at=db_approval.created_at,
        notification_email_addresses=list(
            db_approval.notification_email_addresses
        ),
    )
