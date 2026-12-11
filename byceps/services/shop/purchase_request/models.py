"""
byceps.services.shop.purchase_request.models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import NewType
from uuid import UUID

from byceps.services.shop.product.models import Product, ProductID
from byceps.services.shop.shop.models import ShopID
from byceps.services.site.models import SiteID
from byceps.services.user.models import UserID


PurchaseRequestID = NewType('PurchaseRequestID', UUID)


PurchaseRequestState = Enum(
    'PurchaseRequestState',
    [
        'open',
        'accepted',
        'denied',
        'withdrawn',
    ],
)


@dataclass(frozen=True, kw_only=True)
class PurchaseApproval:
    """A product that can only be bought after a request has been
    accepted.
    """

    product_id: ProductID
    shop_id: ShopID
    created_at: datetime
    notification_email_addresses: list[str]


@dataclass(frozen=True, kw_only=True)
class PurchaseRequestDetails:
    full_name: str
    reference: str
    message: str


@dataclass(frozen=True, kw_only=True)
class PurchaseRequest:
    id: PurchaseRequestID
    created_at: datetime
    shop_id: ShopID
    product_id: ProductID
    site_id: SiteID | None
    user_id: UserID
    state: PurchaseRequestState
    full_name: str
    reference: str
    message: str
    decided_at: datetime | None
    decided_by_id: UserID | None
    decision_note: str | None


@dataclass(frozen=True, kw_only=True)
class PurchaseRequestQuantitiesByState:
    open: int
    accepted: int
    denied: int
    withdrawn: int
    total: int


@dataclass(frozen=True, kw_only=True)
class PurchaseApprovalSummary:
    """Figures on the requests for a product that requires approval."""

    approval: PurchaseApproval
    product: Product
    open: int
    accepted: int
    ordered: int

    @property
    def available(self) -> int:
        return self.product.quantity

    @property
    def accepted_exceeds_available(self) -> bool:
        """Return `True` if more requests have been accepted (but not
        yet ordered) than items are available.
        """
        return (self.accepted - self.ordered) > self.available
