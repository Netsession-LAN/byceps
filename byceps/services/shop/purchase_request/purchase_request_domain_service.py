"""
byceps.services.shop.purchase_request.purchase_request_domain_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Rules for requests to buy products that require approval

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import dataclasses
from datetime import datetime

from byceps.services.site.models import SiteID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .errors import (
    AlreadyOrderedError,
    ApprovalNotRequiredError,
    InvalidStateError,
    RequestAlreadyExistsError,
)
from .models import (
    PurchaseApproval,
    PurchaseRequest,
    PurchaseRequestDetails,
    PurchaseRequestID,
    PurchaseRequestState,
)


def create_request(
    approval: PurchaseApproval | None,
    existing_request: PurchaseRequest | None,
    user_id: UserID,
    site_id: SiteID | None,
    details: PurchaseRequestDetails,
) -> Result[
    PurchaseRequest, ApprovalNotRequiredError | RequestAlreadyExistsError
]:
    """Create a request to buy the product.

    A withdrawn request is replaced by the new one.
    """
    if approval is None:
        return Err(ApprovalNotRequiredError())

    if (
        existing_request is not None
        and existing_request.state != PurchaseRequestState.withdrawn
    ):
        return Err(RequestAlreadyExistsError())

    return Ok(
        PurchaseRequest(
            id=_get_request_id(existing_request),
            created_at=datetime.utcnow(),
            shop_id=approval.shop_id,
            product_id=approval.product_id,
            site_id=site_id,
            user_id=user_id,
            state=PurchaseRequestState.open,
            full_name=details.full_name,
            reference=details.reference,
            message=details.message,
            decided_at=None,
            decided_by_id=None,
            decision_note=None,
        )
    )


def _get_request_id(
    existing_request: PurchaseRequest | None,
) -> PurchaseRequestID:
    if existing_request is not None:
        return existing_request.id

    return PurchaseRequestID(generate_uuid7())


def withdraw_request(
    request: PurchaseRequest,
) -> Result[PurchaseRequest, InvalidStateError]:
    """Withdraw an open request (by the user who made it)."""
    if request.state != PurchaseRequestState.open:
        return Err(InvalidStateError())

    return Ok(_with_state(request, PurchaseRequestState.withdrawn))


def accept_request(
    request: PurchaseRequest, initiator_id: UserID
) -> Result[PurchaseRequest, InvalidStateError]:
    """Accept the request, allowing the user to buy the product."""
    if request.state not in {
        PurchaseRequestState.open,
        PurchaseRequestState.denied,
    }:
        return Err(InvalidStateError())

    return Ok(_decide(request, PurchaseRequestState.accepted, initiator_id))


def deny_request(
    request: PurchaseRequest,
    initiator_id: UserID,
    note: str | None,
    has_ordered: bool,
) -> Result[PurchaseRequest, InvalidStateError | AlreadyOrderedError]:
    """Deny the request, optionally with a note to the user."""
    match _ensure_not_ordered_if_accepted(request, has_ordered):
        case Err(e):
            return Err(e)

    if request.state == PurchaseRequestState.denied:
        return Err(InvalidStateError())

    denied_request = _decide(request, PurchaseRequestState.denied, initiator_id)
    return Ok(dataclasses.replace(denied_request, decision_note=note or None))


def reopen_request(
    request: PurchaseRequest, has_ordered: bool
) -> Result[PurchaseRequest, InvalidStateError | AlreadyOrderedError]:
    """Undo a decision, putting the request back on the list of open
    requests.

    An acceptance can only be revoked as long as the user has not
    ordered the product.
    """
    match _ensure_not_ordered_if_accepted(request, has_ordered):
        case Err(e):
            return Err(e)

    if request.state == PurchaseRequestState.open:
        return Err(InvalidStateError())

    return Ok(
        dataclasses.replace(
            _with_state(request, PurchaseRequestState.open),
            decided_at=None,
            decided_by_id=None,
            decision_note=None,
        )
    )


def check_deletion(
    request: PurchaseRequest,
) -> Result[None, InvalidStateError]:
    """Accepted requests must be kept as they allow a purchase."""
    if request.state == PurchaseRequestState.accepted:
        return Err(InvalidStateError())

    return Ok(None)


def is_purchase_allowed(request: PurchaseRequest | None) -> bool:
    """Return `True` if the request allows to buy the product."""
    return (
        request is not None and request.state == PurchaseRequestState.accepted
    )


def _ensure_not_ordered_if_accepted(
    request: PurchaseRequest, has_ordered: bool
) -> Result[None, InvalidStateError | AlreadyOrderedError]:
    if request.state == PurchaseRequestState.withdrawn:
        return Err(InvalidStateError())

    if request.state == PurchaseRequestState.accepted and has_ordered:
        return Err(AlreadyOrderedError())

    return Ok(None)


def _decide(
    request: PurchaseRequest, state: PurchaseRequestState, initiator_id: UserID
) -> PurchaseRequest:
    return dataclasses.replace(
        _with_state(request, state),
        decided_at=datetime.utcnow(),
        decided_by_id=initiator_id,
        decision_note=None,
    )


def _with_state(
    request: PurchaseRequest, state: PurchaseRequestState
) -> PurchaseRequest:
    return dataclasses.replace(request, state=state)
