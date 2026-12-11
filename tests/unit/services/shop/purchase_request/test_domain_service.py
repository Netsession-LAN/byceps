"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from uuid import UUID

import pytest

from byceps.services.shop.product.models import ProductID
from byceps.services.shop.purchase_request import (
    purchase_request_domain_service as domain_service,
)
from byceps.services.shop.purchase_request.errors import (
    AlreadyOrderedError,
    ApprovalNotRequiredError,
    InvalidStateError,
    RequestAlreadyExistsError,
)
from byceps.services.shop.purchase_request.models import (
    PurchaseApproval,
    PurchaseRequest,
    PurchaseRequestDetails,
    PurchaseRequestID,
    PurchaseRequestState,
)
from byceps.services.shop.shop.models import ShopID
from byceps.services.site.models import SiteID
from byceps.services.user.models import UserID


PRODUCT_ID = ProductID(UUID('00000000-0000-0000-0000-000000000001'))
USER_ID = UserID(UUID('00000000-0000-0000-0000-000000000002'))
ADMIN_ID = UserID(UUID('00000000-0000-0000-0000-000000000003'))
SHOP_ID = ShopID('acme-shop')
SITE_ID = SiteID('acme-site')

APPROVAL = PurchaseApproval(
    product_id=PRODUCT_ID,
    shop_id=SHOP_ID,
    created_at=datetime(2026, 1, 1),
    notification_email_addresses=[],
)

DETAILS = PurchaseRequestDetails(
    full_name='Jane Doe', reference='ACME Club', message='Let me in.'
)

open_ = PurchaseRequestState.open
accepted = PurchaseRequestState.accepted
denied = PurchaseRequestState.denied
withdrawn = PurchaseRequestState.withdrawn


def test_create_request():
    actual = domain_service.create_request(
        APPROVAL, None, USER_ID, SITE_ID, DETAILS
    ).unwrap()

    assert actual.state == open_
    assert actual.shop_id == SHOP_ID
    assert actual.product_id == PRODUCT_ID
    assert actual.site_id == SITE_ID
    assert actual.user_id == USER_ID
    assert actual.full_name == 'Jane Doe'
    assert actual.reference == 'ACME Club'
    assert actual.message == 'Let me in.'
    assert actual.decided_at is None


def test_create_request_without_approval_required():
    result = domain_service.create_request(
        None, None, USER_ID, SITE_ID, DETAILS
    )

    assert result.unwrap_err() == ApprovalNotRequiredError()


@pytest.mark.parametrize('state', [open_, accepted, denied])
def test_create_request_with_existing_request(state):
    existing = build_request(state)

    result = domain_service.create_request(
        APPROVAL, existing, USER_ID, SITE_ID, DETAILS
    )

    assert result.unwrap_err() == RequestAlreadyExistsError()


def test_create_request_replaces_withdrawn_request():
    existing = build_request(withdrawn)

    actual = domain_service.create_request(
        APPROVAL, existing, USER_ID, SITE_ID, DETAILS
    ).unwrap()

    assert actual.id == existing.id
    assert actual.state == open_


def test_withdraw_open_request():
    actual = domain_service.withdraw_request(build_request(open_)).unwrap()

    assert actual.state == withdrawn


@pytest.mark.parametrize('state', [accepted, denied, withdrawn])
def test_withdraw_request_in_other_state(state):
    result = domain_service.withdraw_request(build_request(state))

    assert result.unwrap_err() == InvalidStateError()


@pytest.mark.parametrize('state', [open_, denied])
def test_accept_request(state):
    request = build_request(state, decision_note='Sorry.')

    actual = domain_service.accept_request(request, ADMIN_ID).unwrap()

    assert actual.state == accepted
    assert actual.decided_at is not None
    assert actual.decided_by_id == ADMIN_ID
    assert actual.decision_note is None


@pytest.mark.parametrize('state', [accepted, withdrawn])
def test_accept_request_in_other_state(state):
    result = domain_service.accept_request(build_request(state), ADMIN_ID)

    assert result.unwrap_err() == InvalidStateError()


@pytest.mark.parametrize(
    ('note', 'expected_note'),
    [
        ('All places are taken.', 'All places are taken.'),
        ('', None),
        (None, None),
    ],
)
def test_deny_request(note, expected_note):
    request = build_request(open_)

    actual = domain_service.deny_request(
        request, ADMIN_ID, note, False
    ).unwrap()

    assert actual.state == denied
    assert actual.decided_by_id == ADMIN_ID
    assert actual.decision_note == expected_note


def test_deny_accepted_request_before_order():
    request = build_request(accepted)

    actual = domain_service.deny_request(
        request, ADMIN_ID, None, False
    ).unwrap()

    assert actual.state == denied


def test_deny_accepted_request_after_order():
    request = build_request(accepted)

    result = domain_service.deny_request(request, ADMIN_ID, None, True)

    assert result.unwrap_err() == AlreadyOrderedError()


@pytest.mark.parametrize('state', [denied, withdrawn])
def test_deny_request_in_other_state(state):
    result = domain_service.deny_request(
        build_request(state), ADMIN_ID, None, False
    )

    assert result.unwrap_err() == InvalidStateError()


@pytest.mark.parametrize('state', [accepted, denied])
def test_reopen_request(state):
    request = build_request(state, decision_note='Note')

    actual = domain_service.reopen_request(request, False).unwrap()

    assert actual.state == open_
    assert actual.decided_at is None
    assert actual.decided_by_id is None
    assert actual.decision_note is None


def test_reopen_accepted_request_after_order():
    result = domain_service.reopen_request(build_request(accepted), True)

    assert result.unwrap_err() == AlreadyOrderedError()


@pytest.mark.parametrize('state', [open_, withdrawn])
def test_reopen_request_in_other_state(state):
    result = domain_service.reopen_request(build_request(state), False)

    assert result.unwrap_err() == InvalidStateError()


@pytest.mark.parametrize('state', [open_, denied, withdrawn])
def test_check_deletion(state):
    assert domain_service.check_deletion(build_request(state)).is_ok()


def test_check_deletion_of_accepted_request():
    result = domain_service.check_deletion(build_request(accepted))

    assert result.unwrap_err() == InvalidStateError()


@pytest.mark.parametrize(
    ('state', 'expected'),
    [
        (open_, False),
        (accepted, True),
        (denied, False),
        (withdrawn, False),
    ],
)
def test_is_purchase_allowed(state, expected):
    assert domain_service.is_purchase_allowed(build_request(state)) == expected


def test_is_purchase_allowed_without_request():
    assert not domain_service.is_purchase_allowed(None)


# helpers


def build_request(
    state: PurchaseRequestState, *, decision_note: str | None = None
) -> PurchaseRequest:
    decided = state in {accepted, denied}

    return PurchaseRequest(
        id=PurchaseRequestID(UUID('00000000-0000-0000-0000-000000000004')),
        created_at=datetime(2026, 1, 2),
        shop_id=SHOP_ID,
        product_id=PRODUCT_ID,
        site_id=SITE_ID,
        user_id=USER_ID,
        state=state,
        full_name='Jane Doe',
        reference='ACME Club',
        message='Let me in.',
        decided_at=datetime(2026, 1, 3) if decided else None,
        decided_by_id=ADMIN_ID if decided else None,
        decision_note=decision_note,
    )
