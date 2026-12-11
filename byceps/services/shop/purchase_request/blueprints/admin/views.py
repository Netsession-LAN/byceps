"""
byceps.services.shop.purchase_request.blueprints.admin.views
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import abort, g, request
from flask_babel import gettext

from byceps.services.brand import brand_service
from byceps.services.shop.product import product_service
from byceps.services.shop.purchase_request import (
    purchase_approval_summary_service,
    purchase_request_decision_service,
    purchase_request_email_service,
    purchase_request_service,
)
from byceps.services.shop.purchase_request.errors import AlreadyOrderedError
from byceps.services.shop.purchase_request.models import PurchaseRequestState
from byceps.services.shop.shop import shop_service
from byceps.services.user import user_service
from byceps.util.framework.blueprint import create_blueprint
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.result import Err, Ok
from byceps.util.views import permission_required, redirect_to

from .approval_views import blueprint as approval_blueprint
from .forms import DenyForm


blueprint = create_blueprint('shop_purchase_request_admin', __name__)
blueprint.register_blueprint(approval_blueprint, url_prefix='/approvals')


@blueprint.get('/for_shop/<shop_id>', defaults={'page': 1})
@blueprint.get('/for_shop/<shop_id>/pages/<int:page>')
@permission_required('shop_purchase_request.view')
@templated
def index(shop_id, page):
    """Show the purchase requests for a shop."""
    shop = _get_shop_or_404(shop_id)
    brand = brand_service.get_brand(shop.brand_id)

    only_state = _get_state_arg()
    summaries = purchase_approval_summary_service.get_summaries_for_shop(
        shop.id
    )
    only_product_id = _get_product_id_arg(summaries)
    per_page = request.args.get('per_page', type=int, default=20)

    requests = purchase_request_service.get_requests_for_shop_paginated(
        shop.id,
        page,
        per_page,
        only_state=only_state,
        only_product_id=only_product_id,
    )

    user_ids = {req.user_id for req in requests.items}
    product_ids = {req.product_id for req in requests.items}

    return {
        'shop': shop,
        'brand': brand,
        'summaries': summaries,
        'requests': requests,
        'users_by_id': user_service.get_users_for_admin_indexed_by_id(user_ids),
        'products_by_id': {
            product.id: product
            for product in product_service.get_products(product_ids)
        },
        'states': list(PurchaseRequestState),
        'only_state': only_state,
        'only_product_id': only_product_id,
        'per_page': per_page,
    }


def _get_state_arg() -> PurchaseRequestState | None:
    state_name = request.args.get('state')
    if state_name not in PurchaseRequestState.__members__:
        return None

    return PurchaseRequestState[state_name]


def _get_product_id_arg(summaries):
    product_id_str = request.args.get('product_id')
    for summary in summaries:
        if str(summary.product.id) == product_id_str:
            return summary.product.id

    return None


@blueprint.post('/<uuid:request_id>/accept')
@permission_required('shop_purchase_request.decide')
def accept(request_id):
    """Accept the request."""
    purchase_request = _get_request_or_404(request_id)

    match purchase_request_decision_service.accept_request(
        purchase_request.id, g.user
    ):
        case Ok(accepted_request):
            purchase_request_email_service.send_email_for_accepted_request(
                accepted_request
            )
            flash_success(gettext('The request has been accepted.'))
        case Err(_):
            flash_error(gettext('The request cannot be accepted.'))

    return _redirect_to_index(purchase_request)


@blueprint.get('/<uuid:request_id>/deny')
@permission_required('shop_purchase_request.decide')
@templated
def deny_form(request_id, erroneous_form=None):
    """Show a form to deny the request."""
    purchase_request = _get_request_or_404(request_id)
    shop = shop_service.get_shop(purchase_request.shop_id)

    return {
        'shop': shop,
        'brand': brand_service.get_brand(shop.brand_id),
        'purchase_request': purchase_request,
        'product': product_service.get_product(purchase_request.product_id),
        'requester': user_service.get_user(purchase_request.user_id),
        'form': erroneous_form if erroneous_form else DenyForm(),
    }


@blueprint.post('/<uuid:request_id>/deny')
@permission_required('shop_purchase_request.decide')
def deny(request_id):
    """Deny the request."""
    purchase_request = _get_request_or_404(request_id)

    form = DenyForm(request.form)
    if not form.validate():
        return deny_form(purchase_request.id, form)

    note = (form.note.data or '').strip()

    match purchase_request_decision_service.deny_request(
        purchase_request.id, g.user, note
    ):
        case Ok(denied_request):
            purchase_request_email_service.send_email_for_denied_request(
                denied_request
            )
            flash_success(gettext('The request has been denied.'))
        case Err(e):
            _flash_decision_error(e)

    return _redirect_to_index(purchase_request)


@blueprint.post('/<uuid:request_id>/reopen')
@permission_required('shop_purchase_request.decide')
def reopen(request_id):
    """Undo the decision on the request."""
    purchase_request = _get_request_or_404(request_id)

    match purchase_request_decision_service.reopen_request(purchase_request.id):
        case Ok(_):
            flash_success(gettext('The request is open again.'))
        case Err(e):
            _flash_decision_error(e)

    return _redirect_to_index(purchase_request)


@blueprint.post('/<uuid:request_id>/delete')
@permission_required('shop_purchase_request.decide')
def delete(request_id):
    """Delete the request."""
    purchase_request = _get_request_or_404(request_id)

    match purchase_request_decision_service.delete_request(purchase_request.id):
        case Ok(_):
            flash_success(gettext('The request has been deleted.'))
        case Err(_):
            flash_error(gettext('Accepted requests cannot be deleted.'))

    return _redirect_to_index(purchase_request)


def _flash_decision_error(error) -> None:
    if isinstance(error, AlreadyOrderedError):
        flash_error(gettext('The user has already ordered the product.'))
    else:
        flash_error(gettext('The request is not in a suitable state.'))


def _redirect_to_index(purchase_request):
    return redirect_to('.index', shop_id=purchase_request.shop_id)


def _get_shop_or_404(shop_id):
    shop = shop_service.find_shop(shop_id)

    if shop is None:
        abort(404)

    return shop


def _get_request_or_404(request_id):
    purchase_request = purchase_request_service.find_request(request_id)

    if purchase_request is None:
        abort(404)

    return purchase_request
