"""
byceps.services.shop.purchase_request.errors
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ApprovalNotRequiredError:
    """The product can be bought without a request."""


@dataclass(frozen=True)
class RequestAlreadyExistsError:
    """The user has already requested to buy the product."""


@dataclass(frozen=True)
class InvalidStateError:
    """The request is not in a state that allows this action."""


@dataclass(frozen=True)
class AlreadyOrderedError:
    """The user has already ordered the product."""


PurchaseRequestError = (
    ApprovalNotRequiredError
    | RequestAlreadyExistsError
    | InvalidStateError
    | AlreadyOrderedError
)
