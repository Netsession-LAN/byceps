"""
byceps.services.shop.purchase_request.blueprints.site.decorators
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from functools import wraps

from flask import g
from flask_babel import gettext

from byceps.services.shop.purchase_request import purchase_request_service
from byceps.util.framework.flash import flash_notice
from byceps.util.views import redirect_to


def purchase_approval_required(func):
    """Redirect to the user's purchase request for the product unless
    it has been accepted (or the product does not require approval).

    Expects the product ID as keyword argument `product_id` or as first
    positional argument.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        product_id = kwargs['product_id'] if 'product_id' in kwargs else args[0]

        if not purchase_request_service.is_purchase_allowed(
            g.user.id, {product_id}
        ):
            flash_notice(
                gettext('This product requires an accepted purchase request.')
            )
            return redirect_to(
                'shop_purchase_request.view_for_product', product_id=product_id
            )

        return func(*args, **kwargs)

    return wrapper
