"""
byceps.services.tournament.forms.tournament
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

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
    TextAreaField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    NumberRange,
    Optional,
    Regexp,
)

from byceps.services.tournament.enum_labels import lazy_enum_label
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    RuleTemplateBodyFormat,
    TournamentMode,
)
from byceps.util.l10n import LocalizedForm

from ._common import (
    _TITLE_LABEL,
    _SLUG_FORMAT_MESSAGE,
    _to_optional_int,
    PARTICIPANT_LIMIT_CHOICES,
    SLUG_REGEX,
    SUBSTITUTE_COUNT_CHOICES,
    validate_registration_deadline_order,
    validate_roster_lock_order,
)


class TournamentForm(LocalizedForm):
    slug = StringField(
        lazy_gettext('Slug'),
        validators=[
            InputRequired(),
            Length(max=60),
            Regexp(
                SLUG_REGEX,
                message=_SLUG_FORMAT_MESSAGE,
            ),
        ],
    )
    title = StringField(
        _TITLE_LABEL, validators=[InputRequired(), Length(max=120)]
    )
    subtitle = StringField(
        lazy_gettext('Subtitle'), validators=[Optional(), Length(max=120)]
    )
    tournament_logo_url = SelectField(
        lazy_gettext('Tournament logo'),
        validators=[Optional()],
        choices=[('', '-')],
    )
    is_sponsored = BooleanField(lazy_gettext('Sponsored'))
    sponsor_logo_url = SelectField(
        lazy_gettext('Sponsor logo'),
        validators=[Optional()],
        choices=[('', '-')],
    )
    game = StringField(
        lazy_gettext('Game'), validators=[Optional(), Length(max=120)]
    )
    category_id = SelectField(
        lazy_gettext('Category'),
        validators=[InputRequired()],
        choices=[],
    )
    mode = SelectField(
        lazy_gettext('Mode'),
        validators=[InputRequired()],
        choices=[
            (TournamentMode.duel.value, lazy_enum_label(TournamentMode.duel)),
            (TournamentMode.ffa.value, lazy_enum_label(TournamentMode.ffa)),
        ],
    )
    registration_mode = SelectField(
        lazy_gettext('Registration mode'),
        validators=[InputRequired()],
        choices=[
            ('solo', lazy_enum_label(RegistrationMode.solo)),
            (
                'team_captain_managed',
                lazy_enum_label(RegistrationMode.team_captain_managed),
            ),
            (
                'team_preformed_only',
                lazy_enum_label(RegistrationMode.team_preformed_only),
            ),
            ('mixed', lazy_enum_label(RegistrationMode.mixed)),
        ],
    )
    starts_at = DateTimeLocalField(
        lazy_gettext('Start'), validators=[Optional()]
    )
    visible_on_site = BooleanField(
        lazy_gettext('Visible on the website'), default=True
    )
    rules_template_slug = SelectField(
        lazy_gettext('Rule template'),
        validators=[Optional()],
        choices=[('', '-')],
    )
    registration_open = BooleanField(lazy_gettext('Registration open'))
    registration_deadline = DateTimeLocalField(
        lazy_gettext('Registration deadline'),
        validators=[Optional(), validate_registration_deadline_order],
    )
    roster_lock_at = DateTimeLocalField(
        lazy_gettext('Roster lock'),
        validators=[Optional(), validate_roster_lock_order],
    )
    checkin_open_at = DateTimeLocalField(
        lazy_gettext('Check-in starts'), validators=[Optional()]
    )
    checkin_close_at = DateTimeLocalField(
        lazy_gettext('Check-in ends'), validators=[Optional()]
    )
    team_size = SelectField(
        lazy_gettext('Team size'),
        validators=[InputRequired()],
        choices=[(str(size), str(size)) for size in range(1, 21)],
        coerce=int,
    )
    substitute_count = SelectField(
        lazy_gettext('Substitute'),
        validators=[InputRequired()],
        choices=SUBSTITUTE_COUNT_CHOICES,
        coerce=int,
    )
    participant_limit = SelectField(
        lazy_gettext('Participant limit (teams/players)'),
        validators=[Optional()],
        choices=PARTICIPANT_LIMIT_CHOICES,
        coerce=_to_optional_int,
    )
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
                CoinRefundPolicy.until_tournament_end.value,
                lazy_gettext('Refund until the end of the tournament'),
            ),
            (
                CoinRefundPolicy.until_end_of_round_1.value,
                lazy_gettext('Refund up to and including round 1'),
            ),
        ],
    )
    coin_charge_mode = SelectField(
        lazy_gettext('Who pays?'),
        validators=[InputRequired()],
        choices=[
            (
                CoinChargeMode.captain_only.value,
                lazy_gettext('Captain pays'),
            ),
            (
                CoinChargeMode.all_members.value,
                lazy_gettext('All team members pay'),
            ),
        ],
        default=CoinChargeMode.all_members.value,
    )
    admin_user_ids = SelectMultipleField(
        lazy_gettext('Admins'),
        validators=[Optional()],
        choices=[],
    )

    def set_tournament_logo_choices(
        self, logo_choices: list[tuple[str, str]]
    ) -> None:
        choices = [('', '-')]
        choices.extend(logo_choices)
        self.tournament_logo_url.choices = choices

    def set_sponsor_logo_choices(
        self, logo_choices: list[tuple[str, str]]
    ) -> None:
        choices = [('', '-')]
        choices.extend(logo_choices)
        self.sponsor_logo_url.choices = choices

    def set_admin_user_choices(
        self, user_choices: list[tuple[str, str]]
    ) -> None:
        self.admin_user_ids.choices = user_choices

    def set_category_choices(
        self, category_choices: list[tuple[str, str]]
    ) -> None:
        self.category_id.choices = category_choices

    def set_rules_template_choices(
        self, choices: list[tuple[str, str]]
    ) -> None:
        all_choices = [('', '-')]
        all_choices.extend(choices)
        self.rules_template_slug.choices = all_choices


class TournamentCategoryForm(LocalizedForm):
    title = StringField(
        _TITLE_LABEL,
        validators=[InputRequired(), Length(max=40)],
    )


class TournamentRuleTemplateForm(LocalizedForm):
    slug = StringField(
        lazy_gettext('Slug'),
        validators=[
            InputRequired(),
            Length(max=120),
            Regexp(
                SLUG_REGEX,
                message=_SLUG_FORMAT_MESSAGE,
            ),
        ],
    )
    title = StringField(
        _TITLE_LABEL,
        validators=[InputRequired(), Length(max=120)],
    )
    body_format = SelectField(
        lazy_gettext('Text format'),
        validators=[InputRequired()],
        choices=[
            (RuleTemplateBodyFormat.html.value, 'HTML'),
            (RuleTemplateBodyFormat.markdown.value, 'Markdown'),
        ],
    )
    body = TextAreaField(
        lazy_gettext('Text'),
        validators=[InputRequired(), Length(max=40000)],
    )


class TournamentPrizeForm(LocalizedForm):
    position = IntegerField(
        lazy_gettext('Place'),
        validators=[InputRequired(), NumberRange(min=1, max=999)],
    )
    body_format = SelectField(
        lazy_gettext('Text format'),
        validators=[InputRequired()],
        choices=[
            (RuleTemplateBodyFormat.markdown.value, 'Markdown'),
            (RuleTemplateBodyFormat.html.value, 'HTML'),
        ],
    )
    body = TextAreaField(
        lazy_gettext('Description'),
        validators=[InputRequired(), Length(max=40000)],
    )
