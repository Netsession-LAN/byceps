"""
byceps.services.shop.purchase_request.blueprints.admin.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import SelectField, TextAreaField
from wtforms.validators import InputRequired, Length, Optional

from byceps.services.shop.product.models import Product
from byceps.util.l10n import LocalizedForm


class DenyForm(LocalizedForm):
    note = TextAreaField(
        lazy_gettext('Note to the requester'),
        validators=[Optional(), Length(max=2000)],
    )


class ApprovalCreateForm(LocalizedForm):
    product_id = SelectField(lazy_gettext('Product'), [InputRequired()])

    def set_product_choices(self, products: list[Product]) -> None:
        self.product_id.choices = [
            (str(product.id), f'{product.item_number} – {product.name}')
            for product in products
        ]
