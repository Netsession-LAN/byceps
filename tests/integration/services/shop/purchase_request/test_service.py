"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.shop.purchase_request import (
    purchase_approval_service,
    purchase_approval_summary_service,
    purchase_request_decision_service,
    purchase_request_service,
)
from byceps.services.shop.purchase_request.errors import (
    AlreadyOrderedError,
    ApprovalNotRequiredError,
    InvalidStateError,
    RequestAlreadyExistsError,
)
from byceps.services.shop.purchase_request.models import PurchaseRequestState

from tests.helpers.shop import place_order
from tests.helpers.shop_purchase_request import (
    create_product_requiring_approval,
    create_product_requiring_separate_order,
    DETAILS,
)


def test_require_approval(shop, make_product):
    product = create_product_requiring_separate_order(shop.id)

    approval = purchase_approval_service.require_approval(product).unwrap()

    assert approval.product_id == product.id
    assert approval.shop_id == shop.id
    assert purchase_approval_service.find_approval(product.id) == approval
    assert purchase_approval_service.get_approvals_for_shop(shop.id) == [
        approval
    ]
    assert purchase_approval_service.require_approval(product).is_err()

    purchase_approval_service.remove_approval(product.id)

    assert purchase_approval_service.find_approval(product.id) is None


def test_require_approval_needs_separate_order(shop, make_product):
    product = make_product(shop.id)

    assert purchase_approval_service.require_approval(product).is_err()


def test_create_request(shop, make_user):
    product = create_product_requiring_approval(shop.id)
    user = make_user()

    request = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()

    assert request.state == PurchaseRequestState.open
    assert request.full_name == 'Jane Doe'
    assert (
        purchase_request_service.find_request_for_user_and_product(
            user.id, product.id
        )
        == request
    )

    result = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    )
    assert result.unwrap_err() == RequestAlreadyExistsError()


def test_create_request_for_product_without_approval(
    shop, make_product, make_user
):
    product = make_product(shop.id)
    user = make_user()

    result = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    )

    assert result.unwrap_err() == ApprovalNotRequiredError()


def test_withdraw_and_request_again(shop, make_user):
    product = create_product_requiring_approval(shop.id)
    user = make_user()
    request = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()

    withdrawn = purchase_request_service.withdraw_request(request.id).unwrap()
    assert withdrawn.state == PurchaseRequestState.withdrawn
    assert purchase_request_service.withdraw_request(
        request.id
    ).unwrap_err() == (InvalidStateError())

    renewed = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()
    assert renewed.id == request.id
    assert renewed.state == PurchaseRequestState.open


def test_decisions(shop, make_user, admin_user):
    product = create_product_requiring_approval(shop.id)
    user = make_user()
    request = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()

    assert not purchase_request_service.is_purchase_allowed(
        user.id, {product.id}
    )

    accepted = purchase_request_decision_service.accept_request(
        request.id, admin_user
    ).unwrap()
    assert accepted.decided_by_id == admin_user.id
    assert purchase_request_service.is_purchase_allowed(user.id, {product.id})
    assert purchase_request_decision_service.delete_request(
        request.id
    ).unwrap_err() == (InvalidStateError())

    reopened = purchase_request_decision_service.reopen_request(
        request.id
    ).unwrap()
    assert reopened.state == PurchaseRequestState.open
    assert not purchase_request_service.is_purchase_allowed(
        user.id, {product.id}
    )

    denied = purchase_request_decision_service.deny_request(
        request.id, admin_user, 'Sorry, all places are taken.'
    ).unwrap()
    assert denied.state == PurchaseRequestState.denied
    assert denied.decision_note == 'Sorry, all places are taken.'

    purchase_request_decision_service.delete_request(request.id).unwrap()
    assert purchase_request_service.find_request(request.id) is None


def test_acceptance_cannot_be_revoked_after_order(
    shop, storefront, make_user, make_orderer, admin_user
):
    product = create_product_requiring_approval(shop.id)
    user = make_user()
    request = purchase_request_service.create_request(
        product.id, user.id, None, DETAILS
    ).unwrap()
    purchase_request_decision_service.accept_request(request.id, admin_user)
    place_order(shop, storefront, make_orderer(user), [(product, 1)])

    result = purchase_request_decision_service.reopen_request(request.id)
    assert result.unwrap_err() == AlreadyOrderedError()

    result = purchase_request_decision_service.deny_request(
        request.id, admin_user, None
    )
    assert result.unwrap_err() == AlreadyOrderedError()


def test_products_without_approval_are_unaffected(shop, make_product, user):
    product = make_product(shop.id)

    assert purchase_request_service.is_purchase_allowed(user.id, {product.id})
    assert purchase_request_service.is_purchase_allowed(user.id, set())


def test_quantities_and_summaries(
    shop, storefront, make_user, make_orderer, admin_user
):
    assert (
        purchase_request_service.find_request_quantities_by_state(shop.id)
        is None
    )

    product = create_product_requiring_approval(shop.id, total_quantity=1)
    users = [make_user() for _ in range(4)]
    requests = [
        purchase_request_service.create_request(
            product.id, user.id, None, DETAILS
        ).unwrap()
        for user in users
    ]
    for request in requests[:3]:
        purchase_request_decision_service.accept_request(request.id, admin_user)
    place_order(shop, storefront, make_orderer(users[0]), [(product, 1)])

    quantities = purchase_request_service.find_request_quantities_by_state(
        shop.id
    )
    assert quantities is not None
    assert quantities.open == 1
    assert quantities.accepted == 3
    assert quantities.total == 4

    [summary] = purchase_approval_summary_service.get_summaries_for_shop(
        shop.id
    )
    assert summary.product.id == product.id
    assert summary.open == 1
    assert summary.accepted == 3
    assert summary.ordered == 1
    assert summary.available == 0
    assert summary.accepted_exceeds_available
