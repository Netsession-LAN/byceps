"""
byceps.services.shop.purchase_request.blueprints.site.views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import abort, g, request
from flask_babel import gettext

from byceps.services.shop.order import order_service
from byceps.services.shop.product import product_service
from byceps.services.shop.product.models import Product
from byceps.services.shop.purchase_request import (
    purchase_approval_service,
    purchase_request_notification_service,
    purchase_request_service,
)
from byceps.services.shop.storefront import storefront_service
from byceps.services.site.blueprints.site.navigation import (
    subnavigation_for_view,
)
from byceps.util.framework.blueprint import create_blueprint
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok
from byceps.util.views import login_required, redirect_to

from .forms import RequestForm


blueprint = create_blueprint('shop_purchase_request', __name__)


@blueprint.get('/for_product/<uuid:product_id>')
@login_required
@templated
@subnavigation_for_view('shop')
def view_for_product(product_id, erroneous_form=None):
    """Show the user's request for the product, or a form to request
    to buy it.
    """
    product = _get_product_requiring_approval_or_404(product_id)

    user = g.user
    purchase_request = (
        purchase_request_service.find_request_for_user_and_product(
            user.id, product.id
        )
    )
    has_ordered = order_service.has_user_ordered_product(user.id, product.id)

    form = erroneous_form if erroneous_form else RequestForm()

    return {
        'product': product,
        'purchase_request': purchase_request,
        'has_ordered': has_ordered,
        'form': form,
    }


@blueprint.post('/for_product/<uuid:product_id>')
@login_required
def create(product_id):
    """Request to buy the product."""
    product = _get_product_requiring_approval_or_404(product_id)

    form = RequestForm(request.form)
    if not form.validate():
        return view_for_product(product.id, form)

    match purchase_request_service.create_request(
        product.id, g.user.id, g.site.id, form.get_details()
    ):
        case Ok(purchase_request):
            purchase_request_notification_service.send_email_for_new_request(
                purchase_request
            )
            flash_success(gettext('Your request has been submitted.'))
        case Err(_):
            flash_error(gettext('You have already made a request.'))

    return redirect_to('.view_for_product', product_id=product.id)


@blueprint.post('/for_product/<uuid:product_id>/withdraw')
@login_required
def withdraw(product_id):
    """Withdraw the user's open request for the product."""
    product = _get_product_requiring_approval_or_404(product_id)

    purchase_request = (
        purchase_request_service.find_request_for_user_and_product(
            g.user.id, product.id
        )
    )
    if purchase_request is None:
        abort(404)

    match purchase_request_service.withdraw_request(purchase_request.id):
        case Ok(_):
            flash_success(gettext('Your request has been withdrawn.'))
        case Err(_):
            flash_error(gettext('The request cannot be withdrawn anymore.'))

    return redirect_to('.view_for_product', product_id=product.id)


def _get_product_requiring_approval_or_404(product_id) -> Product:
    storefront_id = g.site.storefront_id
    if storefront_id is None:
        abort(404)

    storefront = storefront_service.get_storefront(storefront_id)

    product = product_service.find_product(product_id)
    if (
        product is None
        or product.shop_id != storefront.shop_id
        or purchase_approval_service.find_approval(product.id) is None
    ):
        abort(404)

    return product
