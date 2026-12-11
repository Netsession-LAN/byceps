"""
byceps.services.shop.purchase_request.blueprints.admin.approval_views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Settings which products require approval

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from uuid import UUID

from flask import abort, request
from flask_babel import gettext

from byceps.services.brand import brand_service
from byceps.services.shop.product import product_service
from byceps.services.shop.purchase_request import purchase_approval_service
from byceps.services.shop.shop import shop_service
from byceps.util.framework.blueprint import create_blueprint
from byceps.util.framework.flash import flash_success
from byceps.util.framework.templating import templated
from byceps.util.views import permission_required, redirect_to

from .forms import ApprovalCreateForm


blueprint = create_blueprint('approvals', __name__)


REQUESTS_INDEX_ENDPOINT = 'shop_purchase_request_admin.index'


@blueprint.get('/for_shop/<shop_id>/create')
@permission_required('shop_product.administrate')
@templated
def create_approval_form(shop_id, erroneous_form=None):
    """Show a form to require approval for a product."""
    shop = _get_shop_or_404(shop_id)

    form = erroneous_form if erroneous_form else ApprovalCreateForm()
    form.set_product_choices(_get_products_available_for_approval(shop.id))

    return {
        'shop': shop,
        'brand': brand_service.get_brand(shop.brand_id),
        'form': form,
    }


@blueprint.post('/for_shop/<shop_id>')
@permission_required('shop_product.administrate')
def create_approval(shop_id):
    """Require approval for a product."""
    shop = _get_shop_or_404(shop_id)

    form = ApprovalCreateForm(request.form)
    form.set_product_choices(_get_products_available_for_approval(shop.id))
    if not form.validate():
        return create_approval_form(shop.id, form)

    product = product_service.get_product(UUID(form.product_id.data))

    purchase_approval_service.require_approval(product)

    flash_success(
        gettext(
            'Product "%(name)s" can now only be bought after a request has been accepted.',
            name=product.name,
        )
    )

    return redirect_to(REQUESTS_INDEX_ENDPOINT, shop_id=shop.id)


@blueprint.post('/<uuid:product_id>/remove')
@permission_required('shop_product.administrate')
def remove_approval(product_id):
    """Allow to buy the product without a request again."""
    approval = purchase_approval_service.find_approval(product_id)
    if approval is None:
        abort(404)

    purchase_approval_service.remove_approval(approval.product_id)

    flash_success(gettext('The product can be bought without a request again.'))

    return redirect_to(REQUESTS_INDEX_ENDPOINT, shop_id=approval.shop_id)


def _get_products_available_for_approval(shop_id):
    """Return the shop's products that require a separate order and do
    not require approval yet.
    """
    products = product_service.get_products_for_shop(shop_id)
    product_ids_requiring_approval = (
        purchase_approval_service.get_product_ids_requiring_approval(
            product.id for product in products
        )
    )

    return [
        product
        for product in products
        if product.separate_order_required
        and not product.archived
        and product.id not in product_ids_requiring_approval
    ]


def _get_shop_or_404(shop_id):
    shop = shop_service.find_shop(shop_id)

    if shop is None:
        abort(404)

    return shop
