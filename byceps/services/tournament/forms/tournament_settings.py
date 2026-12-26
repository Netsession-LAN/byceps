"""
byceps.services.tournament.forms.tournament_settings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

One small form per section of the settings of a tournament.

Validators that compare times with fields of another section read the
stored times from `form.stored_times`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    BooleanField,
    DateTimeLocalField,
    IntegerField,
    SelectField,
    SelectMultipleField,
    StringField,
)
from wtforms.validators import InputRequired, Length, NumberRange, Optional

from byceps.services.tournament.models import CoinChargeMode, CoinRefundPolicy
from byceps.util.l10n import LocalizedForm

from ._common import (
    SUBSTITUTE_COUNT_CHOICES,
    validate_checkin_order,
    validate_roster_lock_order,
    validate_start_after_stored_times,
)
from .tournament_fields import (
    category_field,
    game_field,
    mode_field,
    participant_limit_field,
    registration_deadline_field,
    registration_mode_field,
    starts_at_field,
    team_size_field,
    title_field,
)


def _empty_choice_first(choices: list[tuple[str, str]]) -> list:
    return [('', '-'), *choices]


class GeneralSettingsForm(LocalizedForm):
    title = title_field()
    subtitle = StringField(
        lazy_gettext('Subtitle'), validators=[Optional(), Length(max=120)]
    )
    game = game_field()
    category_id = category_field()
    tournament_logo_url = SelectField(
        lazy_gettext('Tournament logo'),
        validators=[Optional()],
        choices=[('', '-')],
    )
    rules_template_slug = SelectField(
        lazy_gettext('Rule template'),
        validators=[Optional()],
        choices=[('', '-')],
    )
    starts_at = starts_at_field(validate_start_after_stored_times)

    def set_category_choices(self, choices: list[tuple[str, str]]) -> None:
        self.category_id.choices = choices

    def set_tournament_logo_choices(
        self, choices: list[tuple[str, str]]
    ) -> None:
        self.tournament_logo_url.choices = _empty_choice_first(choices)

    def set_rules_template_choices(
        self, choices: list[tuple[str, str]]
    ) -> None:
        self.rules_template_slug.choices = _empty_choice_first(choices)


class RegistrationSettingsForm(LocalizedForm):
    registration_mode = registration_mode_field()
    team_size = team_size_field(default=2)
    participant_limit = participant_limit_field()
    registration_deadline = registration_deadline_field()


class CheckinSettingsForm(LocalizedForm):
    use_checkin = BooleanField(lazy_gettext('Use check-in'))
    checkin_open_at = DateTimeLocalField(
        lazy_gettext('Check-in starts'), validators=[Optional()]
    )
    checkin_close_at = DateTimeLocalField(
        lazy_gettext('Check-in ends'), validators=[Optional()]
    )

    def validate_checkin_close_at(self, field) -> None:
        """Check the order of the times only if check-in is used."""
        if self.use_checkin.data:
            validate_checkin_order(self, field)


class CoinsSettingsForm(LocalizedForm):
    coin_cost = IntegerField(
        lazy_gettext('Coin cost'),
        validators=[InputRequired(), NumberRange(min=0, max=100000)],
        default=0,
    )
    coin_refund_policy = SelectField(
        lazy_gettext('Refund'),
        validators=[InputRequired()],
        choices=[
            (
                CoinRefundPolicy.until_first_match.value,
                lazy_gettext('Refund until the first own match'),
            ),
            (
                CoinRefundPolicy.until_start.value,
                lazy_gettext('Refund until the tournament starts'),
            ),
        ],
    )
    coin_charge_mode = SelectField(
        lazy_gettext('Who pays?'),
        validators=[InputRequired()],
        choices=[
            (CoinChargeMode.captain_only.value, lazy_gettext('Captain pays')),
            (
                CoinChargeMode.all_members.value,
                lazy_gettext('All team members pay'),
            ),
        ],
    )


class AdvancedSettingsForm(LocalizedForm):
    mode = mode_field()
    substitute_count = SelectField(
        lazy_gettext('Substitute'),
        validators=[InputRequired()],
        choices=SUBSTITUTE_COUNT_CHOICES,
        coerce=int,
    )
    roster_lock_at = DateTimeLocalField(
        lazy_gettext('Roster lock'),
        validators=[Optional(), validate_roster_lock_order],
    )
    is_sponsored = BooleanField(lazy_gettext('Sponsored'))
    sponsor_logo_url = SelectField(
        lazy_gettext('Sponsor logo'),
        validators=[Optional()],
        choices=[('', '-')],
    )
    admin_user_ids = SelectMultipleField(
        lazy_gettext('Admins'), validators=[Optional()], choices=[]
    )
    visible_on_site = BooleanField(lazy_gettext('Visible on the website'))
    registration_open = BooleanField(lazy_gettext('Registration open'))

    def set_sponsor_logo_choices(self, choices: list[tuple[str, str]]) -> None:
        self.sponsor_logo_url.choices = _empty_choice_first(choices)

    def set_admin_user_choices(self, choices: list[tuple[str, str]]) -> None:
        self.admin_user_ids.choices = choices
