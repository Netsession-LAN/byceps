"""
byceps.services.shop.purchase_request.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid


if TYPE_CHECKING:
    hybrid_property = property
else:
    from sqlalchemy.ext.hybrid import hybrid_property

from byceps.database import db
from byceps.services.shop.product.models import ProductID
from byceps.services.shop.shop.models import ShopID
from byceps.services.site.models import SiteID
from byceps.services.user.models import UserID

from .models import PurchaseRequestID, PurchaseRequestState


class DbPurchaseApproval(db.Model):
    """A product that can only be bought after a request has been
    accepted.
    """

    __tablename__ = 'shop_purchase_approval_products'

    product_id: Mapped[ProductID] = mapped_column(
        Uuid, ForeignKey('shop_products.id'), primary_key=True
    )
    shop_id: Mapped[ShopID] = mapped_column(
        UnicodeText, ForeignKey('shops.id'), index=True
    )
    created_at: Mapped[datetime]
    notification_email_addresses: Mapped[list[str]] = mapped_column(JSONB)

    def __init__(
        self,
        product_id: ProductID,
        shop_id: ShopID,
        created_at: datetime,
        notification_email_addresses: list[str],
    ) -> None:
        self.product_id = product_id
        self.shop_id = shop_id
        self.created_at = created_at
        self.notification_email_addresses = notification_email_addresses


class DbPurchaseRequest(db.Model):
    """A user's request to be allowed to buy a product."""

    __tablename__ = 'shop_purchase_requests'
    __table_args__ = (UniqueConstraint('product_id', 'user_id'),)

    id: Mapped[PurchaseRequestID] = mapped_column(Uuid, primary_key=True)
    created_at: Mapped[datetime]
    shop_id: Mapped[ShopID] = mapped_column(
        UnicodeText, ForeignKey('shops.id'), index=True
    )
    product_id: Mapped[ProductID] = mapped_column(
        Uuid, ForeignKey('shop_products.id'), index=True
    )
    site_id: Mapped[SiteID | None] = mapped_column(
        UnicodeText, ForeignKey('sites.id')
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    _state: Mapped[str] = mapped_column('state', UnicodeText, index=True)
    full_name: Mapped[str] = mapped_column(UnicodeText)
    reference: Mapped[str] = mapped_column(UnicodeText)
    message: Mapped[str] = mapped_column(UnicodeText)
    decided_at: Mapped[datetime | None]
    decided_by_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    decision_note: Mapped[str | None] = mapped_column(UnicodeText)

    @hybrid_property
    def state(self) -> PurchaseRequestState:
        return PurchaseRequestState[self._state]

    @state.setter
    def state(self, state: PurchaseRequestState) -> None:
        self._state = state.name
