"""
byceps.services.shop.purchase_request.blueprints.site.views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import abort, g, request
from flask_babel import gettext

from byceps.services.shop.order import order_service
from byceps.services.shop.product import (
    product_domain_service,
    product_service,
)
from byceps.services.shop.product.models import Product
from byceps.services.shop.purchase_request import (
    purchase_approval_service,
    purchase_request_notification_service,
    purchase_request_service,
)
from byceps.services.shop.shop.models import ShopID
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


_REQUEST_PAGE = '.view_for_product'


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
        'is_available': _is_available(product),
        'form': form,
    }


@blueprint.get('/for_product_named/<name>')
def view_for_product_named(name):
    """Redirect to the request page of the product with that name (in
    the shop of the site), so that a page can link to it without knowing
    the product ID.
    """
    shop_id = _get_shop_id_or_404()

    product = _find_product_by_name(shop_id, name)
    if product is None:
        abort(404)

    product = _get_product_requiring_approval_or_404(product.id)

    return redirect_to(_REQUEST_PAGE, product_id=product.id)


@blueprint.post('/for_product/<uuid:product_id>')
@login_required
def create(product_id):
    """Request to buy the product."""
    product = _get_product_requiring_approval_or_404(product_id)

    if not _is_available(product):
        flash_error(_not_available_message())
        return redirect_to(_REQUEST_PAGE, product_id=product.id)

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

    return redirect_to(_REQUEST_PAGE, product_id=product.id)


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

    return redirect_to(_REQUEST_PAGE, product_id=product.id)


def _get_product_requiring_approval_or_404(product_id) -> Product:
    shop_id = _get_shop_id_or_404()

    product = product_service.find_product(product_id)
    if (
        product is None
        or product.shop_id != shop_id
        or purchase_approval_service.find_approval(product.id) is None
    ):
        abort(404)

    return product


def _is_available(product: Product) -> bool:
    """Return `True` if the product can be requested: not archived, not
    sold out, and within its availability period (like a direct order
    of it requires)."""
    return (
        not product.archived
        and product.quantity > 0
        and product_domain_service.is_product_available_now(product)
    )


def _not_available_message() -> str:
    return gettext('The product is not available, so it cannot be requested.')


def _get_shop_id_or_404() -> ShopID:
    storefront_id = g.site.storefront_id
    if storefront_id is None:
        abort(404)

    return storefront_service.get_storefront(storefront_id).shop_id


def _find_product_by_name(shop_id: ShopID, name: str) -> Product | None:
    """Return the product with that name; names are unique per shop,
    regardless of case."""
    name = name.lower()
    return next(
        (
            product
            for product in product_service.get_products_for_shop(shop_id)
            if product.name.lower() == name
        ),
        None,
    )
