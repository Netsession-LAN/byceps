"""
byceps.services.shop.purchase_request.blueprints.site.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

from byceps.services.shop.purchase_request.models import PurchaseRequestDetails
from byceps.util.l10n import LocalizedForm


class RequestForm(LocalizedForm):
    full_name = StringField(
        lazy_gettext('Name'), validators=[DataRequired(), Length(max=80)]
    )
    reference = StringField(
        lazy_gettext('Reference'),
        validators=[DataRequired(), Length(max=200)],
    )
    message = TextAreaField(
        lazy_gettext('Message'),
        validators=[DataRequired(), Length(max=2000)],
    )

    def get_details(self) -> PurchaseRequestDetails:
        return PurchaseRequestDetails(
            full_name=self.full_name.data.strip(),
            reference=self.reference.data.strip(),
            message=self.message.data.strip(),
        )
