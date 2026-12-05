"""
byceps.services.tournament.forms.coin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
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
    ValidationError,
)

from byceps.services.tournament.coin_naming import normalize_coin_names
from byceps.util.l10n import LocalizedForm


class CoinSettingsForm(LocalizedForm):
    enabled = BooleanField(lazy_gettext('Coins enabled'))
    default_coin_amount = IntegerField(
        lazy_gettext('Starting balance per ticket'),
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
        default=0,
    )
    coin_name_singular = StringField(
        lazy_gettext('Name (singular)'),
        validators=[Optional(), Length(max=40)],
    )
    coin_name_plural = StringField(
        lazy_gettext('Name (plural)'),
        validators=[Optional(), Length(max=40)],
    )

    # An empty field skips its validators (`Optional`), so the other,
    # filled one reports that a name needs both forms.
    def validate_coin_name_singular(self, field) -> None:
        self._validate_coin_names()

    def validate_coin_name_plural(self, field) -> None:
        self._validate_coin_names()

    def _validate_coin_names(self) -> None:
        result = normalize_coin_names(
            self.coin_name_singular.data, self.coin_name_plural.data
        )
        if result.is_err():
            raise ValidationError(result.unwrap_err())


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
