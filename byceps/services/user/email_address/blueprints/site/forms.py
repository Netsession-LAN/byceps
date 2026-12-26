"""
byceps.services.user.email_address.blueprints.site.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import StringField
from wtforms.validators import InputRequired

from byceps.util.turnstile import TurnstileProtectedForm


class RequestConfirmationEmailForm(TurnstileProtectedForm):
    turnstile_action = 'email_confirmation_request'

    screen_name = StringField(lazy_gettext('Username'), [InputRequired()])
