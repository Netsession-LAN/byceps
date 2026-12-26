"""
byceps.services.shop.product.product_ticket_issuance_repository
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.database import db

from . import product_repository
from .models import ProductID, ProductTypeParams


def update_type_params(
    product_id: ProductID, type_params: ProductTypeParams
) -> None:
    """Replace the product's type-specific parameters."""
    db_product = product_repository.find_db_product(product_id)
    if db_product is None:
        raise product_repository.UnknownProductIdError(product_id)

    db_product.type_params = type_params

    db.session.commit()
