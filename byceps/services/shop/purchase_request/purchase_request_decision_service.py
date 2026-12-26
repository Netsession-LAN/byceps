"""
byceps.services.shop.purchase_request.purchase_request_decision_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Decisions on requests to buy products that require approval

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import delete

from byceps.database import db
from byceps.services.shop.order import order_service
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import purchase_request_domain_service, purchase_request_service
from .dbmodels import DbPurchaseRequest
from .errors import AlreadyOrderedError, InvalidStateError
from .models import PurchaseRequest, PurchaseRequestID


def accept_request(
    request_id: PurchaseRequestID, initiator: User
) -> Result[PurchaseRequest, InvalidStateError]:
    """Accept the request, allowing the user to buy the product."""
    request = purchase_request_service.get_request(request_id)

    accept_result = purchase_request_domain_service.accept_request(
        request, initiator.id
    )
    if accept_result.is_err():
        return Err(accept_result.unwrap_err())

    accepted_request = accept_result.unwrap()

    purchase_request_service.persist_request(accepted_request)

    return Ok(accepted_request)


def deny_request(
    request_id: PurchaseRequestID, initiator: User, note: str | None
) -> Result[PurchaseRequest, InvalidStateError | AlreadyOrderedError]:
    """Deny the request, optionally with a note to the user."""
    request = purchase_request_service.get_request(request_id)
    has_ordered = _has_ordered(request)

    deny_result = purchase_request_domain_service.deny_request(
        request, initiator.id, note, has_ordered
    )
    if deny_result.is_err():
        return Err(deny_result.unwrap_err())

    denied_request = deny_result.unwrap()

    purchase_request_service.persist_request(denied_request)

    return Ok(denied_request)


def reopen_request(
    request_id: PurchaseRequestID,
) -> Result[PurchaseRequest, InvalidStateError | AlreadyOrderedError]:
    """Undo the decision on the request.

    An acceptance can only be revoked as long as the user has not
    ordered the product.
    """
    request = purchase_request_service.get_request(request_id)
    has_ordered = _has_ordered(request)

    reopen_result = purchase_request_domain_service.reopen_request(
        request, has_ordered
    )
    if reopen_result.is_err():
        return Err(reopen_result.unwrap_err())

    reopened_request = reopen_result.unwrap()

    purchase_request_service.persist_request(reopened_request)

    return Ok(reopened_request)


def delete_request(
    request_id: PurchaseRequestID,
) -> Result[None, InvalidStateError]:
    """Delete the request, unless it has been accepted."""
    request = purchase_request_service.get_request(request_id)

    match purchase_request_domain_service.check_deletion(request):
        case Err(e):
            return Err(e)

    db.session.execute(delete(DbPurchaseRequest).filter_by(id=request.id))
    db.session.commit()

    return Ok(None)


def _has_ordered(request: PurchaseRequest) -> bool:
    return order_service.has_user_ordered_product(
        request.user_id, request.product_id
    )
