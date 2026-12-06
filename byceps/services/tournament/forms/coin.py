"""
byceps.services.tournament.forms.coin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    BooleanField,
    IntegerField,
    StringField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    NumberRange,
    Optional,
)

from byceps.util.l10n import LocalizedForm


class CoinSettingsForm(LocalizedForm):
    enabled = BooleanField(lazy_gettext('Coins enabled'))
    default_coin_amount = IntegerField(
        lazy_gettext('Starting balance per ticket'),
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
        default=0,
    )


class CoinAdjustmentForm(LocalizedForm):
    screen_name = StringField(
        lazy_gettext('User'),
        validators=[InputRequired(), Length(max=40)],
    )
    plus_amount = IntegerField(
        lazy_gettext('Plus coins'),
        validators=[Optional(), NumberRange(min=0, max=100000)],
        default=0,
    )
    minus_amount = IntegerField(
        lazy_gettext('Minus coins'),
        validators=[Optional(), NumberRange(min=0, max=100000)],
        default=0,
    )
    note = StringField(
        lazy_gettext('Reason'),
        validators=[Optional(), Length(max=200)],
    )
