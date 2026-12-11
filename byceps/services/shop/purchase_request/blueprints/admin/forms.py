"""
byceps.services.shop.purchase_request.blueprints.admin.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from flask_babel import gettext, lazy_gettext
from wtforms import SelectField, TextAreaField
from wtforms.validators import InputRequired, Length, Optional, ValidationError

from byceps.services.shop.product.models import Product
from byceps.util.l10n import LocalizedForm


EMAIL_ADDRESS_PATTERN = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


class DenyForm(LocalizedForm):
    note = TextAreaField(
        lazy_gettext('Note to the requester'),
        validators=[Optional(), Length(max=2000)],
    )


class ApprovalUpdateForm(LocalizedForm):
    notification_email_addresses = TextAreaField(
        lazy_gettext('Email addresses to notify about new requests'),
        validators=[Optional(), Length(max=2000)],
    )

    @staticmethod
    def validate_notification_email_addresses(form, field):
        for address in split_email_addresses(field.data):
            if EMAIL_ADDRESS_PATTERN.match(address) is None:
                raise ValidationError(
                    gettext(
                        'Invalid email address: %(address)s', address=address
                    )
                )

    def get_notification_email_addresses(self) -> list[str]:
        return split_email_addresses(self.notification_email_addresses.data)


class ApprovalCreateForm(ApprovalUpdateForm):
    product_id = SelectField(lazy_gettext('Product'), [InputRequired()])

    def set_product_choices(self, products: list[Product]) -> None:
        self.product_id.choices = [
            (str(product.id), f'{product.item_number} – {product.name}')
            for product in products
        ]


def split_email_addresses(value: str | None) -> list[str]:
    """Return the addresses, one per line (or separated by commas)."""
    if not value:
        return []

    return [
        address.strip()
        for address in re.split(r'[\n,;]', value)
        if address.strip()
    ]
