"""
byceps.services.shop.product.blueprints.admin.views_ticket_issuance
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When the tickets of a ticket product are issued

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import abort, request
from flask_babel import gettext

from byceps.services.shop.product import (
    product_service,
    product_ticket_issuance_service,
)
from byceps.services.shop.product.models import ProductType
from byceps.util.framework.flash import flash_success
from byceps.util.views import permission_required, redirect_to

from .forms import TicketIssuanceUpdateForm
from .views import blueprint


@blueprint.post('/<uuid:product_id>/ticket_issuance')
@permission_required('shop_product.administrate')
def update_ticket_issuance(product_id):
    """Set when the tickets of a ticket product are issued."""
    product = product_service.find_product(product_id)
    if product is None or product.type_ != ProductType.ticket:
        abort(404)

    form = TicketIssuanceUpdateForm(request.form)

    product_ticket_issuance_service.set_tickets_issued_on_order(
        product.id, form.issue_tickets_on_order.data
    )

    flash_success(gettext('The ticket issuance has been updated.'))
    return redirect_to('.view', product_id=product.id)
