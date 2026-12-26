"""
byceps.services.shop.purchase_request.purchase_request_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Requests to buy products that require approval

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections.abc import Iterable

from sqlalchemy import select

from byceps.database import db, paginate, Pagination
from byceps.services.shop.product.models import ProductID
from byceps.services.shop.shop.models import ShopID
from byceps.services.site.models import SiteID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result

from . import purchase_approval_service, purchase_request_domain_service
from .dbmodels import DbPurchaseRequest
from .errors import (
    ApprovalNotRequiredError,
    InvalidStateError,
    RequestAlreadyExistsError,
)
from .models import (
    PurchaseRequest,
    PurchaseRequestDetails,
    PurchaseRequestID,
    PurchaseRequestQuantitiesByState,
    PurchaseRequestState,
)


def create_request(
    product_id: ProductID,
    user_id: UserID,
    site_id: SiteID | None,
    details: PurchaseRequestDetails,
) -> Result[
    PurchaseRequest, ApprovalNotRequiredError | RequestAlreadyExistsError
]:
    """Request to buy the product."""
    approval = purchase_approval_service.find_approval(product_id)
    existing_request = find_request_for_user_and_product(user_id, product_id)

    create_result = purchase_request_domain_service.create_request(
        approval, existing_request, user_id, site_id, details
    )
    if create_result.is_err():
        return Err(create_result.unwrap_err())

    request = create_result.unwrap()

    if existing_request is None:
        db_request = DbPurchaseRequest(
            id=request.id,
            shop_id=request.shop_id,
            product_id=request.product_id,
            user_id=request.user_id,
        )
        db.session.add(db_request)
    else:
        db_request = _get_db_request(request.id)

    _update_db_request(db_request, request)
    db.session.commit()

    return Ok(request)


def withdraw_request(
    request_id: PurchaseRequestID,
) -> Result[PurchaseRequest, InvalidStateError]:
    """Withdraw an open request."""
    request = get_request(request_id)

    withdraw_result = purchase_request_domain_service.withdraw_request(request)
    if withdraw_result.is_err():
        return Err(withdraw_result.unwrap_err())

    withdrawn_request = withdraw_result.unwrap()

    persist_request(withdrawn_request)

    return Ok(withdrawn_request)


def persist_request(request: PurchaseRequest) -> None:
    """Store the request's changed attributes."""
    db_request = _get_db_request(request.id)

    _update_db_request(db_request, request)
    db.session.commit()


def _update_db_request(
    db_request: DbPurchaseRequest, request: PurchaseRequest
) -> None:
    db_request.created_at = request.created_at
    db_request.site_id = request.site_id
    db_request.state = request.state
    db_request.full_name = request.full_name
    db_request.reference = request.reference
    db_request.message = request.message
    db_request.decided_at = request.decided_at
    db_request.decided_by_id = request.decided_by_id
    db_request.decision_note = request.decision_note


def find_request(request_id: PurchaseRequestID) -> PurchaseRequest | None:
    """Return the request, if found."""
    db_request = db.session.get(DbPurchaseRequest, request_id)

    if db_request is None:
        return None

    return _db_entity_to_request(db_request)


def get_request(request_id: PurchaseRequestID) -> PurchaseRequest:
    """Return the request."""
    request = find_request(request_id)

    if request is None:
        raise ValueError(f'Unknown purchase request ID "{request_id}"')

    return request


def find_request_for_user_and_product(
    user_id: UserID, product_id: ProductID
) -> PurchaseRequest | None:
    """Return the user's request for the product, if any."""
    db_request = db.session.scalars(
        select(DbPurchaseRequest).filter_by(
            user_id=user_id, product_id=product_id
        )
    ).one_or_none()

    if db_request is None:
        return None

    return _db_entity_to_request(db_request)


def get_requests_for_shop_paginated(
    shop_id: ShopID,
    page: int,
    per_page: int,
    *,
    only_state: PurchaseRequestState | None = None,
    only_product_id: ProductID | None = None,
) -> Pagination:
    """Return the shop's requests, open ones first, oldest first."""
    stmt = select(DbPurchaseRequest).filter_by(shop_id=shop_id)

    if only_state is not None:
        stmt = stmt.filter_by(_state=only_state.name)

    if only_product_id is not None:
        stmt = stmt.filter_by(product_id=only_product_id)

    stmt = stmt.order_by(
        (DbPurchaseRequest._state != PurchaseRequestState.open.name),
        DbPurchaseRequest.created_at,
    )

    return paginate(stmt, page, per_page, item_mapper=_db_entity_to_request)


def get_request_quantities_by_state(
    shop_id: ShopID,
) -> PurchaseRequestQuantitiesByState:
    """Return the number of requests per state for the shop."""
    rows = db.session.execute(
        select(DbPurchaseRequest._state, db.func.count(DbPurchaseRequest.id))
        .filter_by(shop_id=shop_id)
        .group_by(DbPurchaseRequest._state)
    ).tuples()

    quantities = {state.name: 0 for state in PurchaseRequestState}
    for state_name, quantity in rows:
        quantities[state_name] = quantity

    return PurchaseRequestQuantitiesByState(
        open=quantities['open'],
        accepted=quantities['accepted'],
        denied=quantities['denied'],
        withdrawn=quantities['withdrawn'],
        total=sum(quantities.values()),
    )


def find_request_quantities_by_state(
    shop_id: ShopID,
) -> PurchaseRequestQuantitiesByState | None:
    """Return the number of requests per state for the shop, or `None`
    if none of its products requires approval.
    """
    if not purchase_approval_service.get_approvals_for_shop(shop_id):
        return None

    return get_request_quantities_by_state(shop_id)


def is_purchase_allowed(
    user_id: UserID, product_ids: Iterable[ProductID]
) -> bool:
    """Return `True` if the user may buy all of the products.

    Products that require approval may only be bought after the user's
    request has been accepted.
    """
    product_ids_requiring_approval = (
        purchase_approval_service.get_product_ids_requiring_approval(
            product_ids
        )
    )

    return all(
        purchase_request_domain_service.is_purchase_allowed(
            find_request_for_user_and_product(user_id, product_id)
        )
        for product_id in product_ids_requiring_approval
    )


def _get_db_request(request_id: PurchaseRequestID) -> DbPurchaseRequest:
    db_request = db.session.get(DbPurchaseRequest, request_id)

    if db_request is None:
        raise ValueError(f'Unknown purchase request ID "{request_id}"')

    return db_request


def _db_entity_to_request(db_request: DbPurchaseRequest) -> PurchaseRequest:
    return PurchaseRequest(
        id=db_request.id,
        created_at=db_request.created_at,
        shop_id=db_request.shop_id,
        product_id=db_request.product_id,
        site_id=db_request.site_id,
        user_id=db_request.user_id,
        state=db_request.state,
        full_name=db_request.full_name,
        reference=db_request.reference,
        message=db_request.message,
        decided_at=db_request.decided_at,
        decided_by_id=db_request.decided_by_id,
        decision_note=db_request.decision_note,
    )
