"""
byceps.services.tournament.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from flask_babel import lazy_gettext
from wtforms import (
    BooleanField,
    DateTimeLocalField,
    FileField,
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

from byceps.util.l10n import LocalizedForm

from .domain_service import ADMIN_SETTABLE_PARTICIPANT_STATUSES
from .enum_labels import (
    lazy_enum_label,
    RESULT_REPORT_MODE_LABELS,
)
from .models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    RuleTemplateBodyFormat,
    StageType,
    TournamentMode,
)
from .stage_form_choices import build_stage_form_type_choices


SLUG_REGEX = re.compile(r'^[a-z0-9-]+$')
TEAM_ONLY_REGISTRATION_MODES = {
    RegistrationMode.team_captain_managed,
    RegistrationMode.team_preformed_only,
}

PARTICIPANT_LIMIT_CHOICES = [
    ('', '-'),
    ('8', '8'),
    ('16', '16'),
    ('32', '32'),
    ('64', '64'),
    ('128', '128'),
    ('256', '256'),
    ('512', '512'),
    ('1024', '1024'),
]

FFA_MAX_PLAYERS_PER_MATCH_CHOICES = [
    (count, str(count))
    for count in [
        *range(2, 17),
        20,
        24,
        32,
        48,
        64,
    ]
]

SUBSTITUTE_COUNT_CHOICES = [(str(count), str(count)) for count in range(0, 21)]

PARTICIPANT_DISQUALIFY_REASON_CODE_CHOICES = [
    ('admin_disqualification', lazy_gettext('Administrative disqualification')),
    ('rules_violation', lazy_gettext('Rules violation')),
    ('cheating', lazy_gettext('Cheating')),
    ('no_show', lazy_gettext('Did not show up')),
    ('unsportsmanlike_conduct', lazy_gettext('Unsporting behavior')),
    ('other', lazy_gettext('Other')),
]

MATCH_DISPUTE_REASON_CODE_CHOICES = [
    ('admin_dispute', lazy_gettext('Administrative dispute')),
    ('score_conflict', lazy_gettext('Result conflict')),
    ('rules_issue', lazy_gettext('Rules issue')),
    ('technical_issue', lazy_gettext('Technical problem')),
    ('no_show_claim', lazy_gettext('No-show')),
    ('other', lazy_gettext('Other')),
]


def _to_optional_int(value: str | int | None) -> int | None:
    if isinstance(value, int):
        return value

    if value is None:
        return None

    stripped = str(value).strip()
    if not stripped:
        return None

    return int(stripped)


class TournamentForm(LocalizedForm):
    slug = StringField(
        lazy_gettext('Slug'),
        validators=[
            InputRequired(),
            Length(max=60),
            Regexp(
                SLUG_REGEX,
                message=lazy_gettext(
                    'Lowercase letters, digits and hyphens are allowed.'
                ),
            ),
        ],
    )
    title = StringField(
        lazy_gettext('Title'), validators=[InputRequired(), Length(max=120)]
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
        lazy_gettext('Registration deadline'), validators=[Optional()]
    )
    roster_lock_at = DateTimeLocalField(
        lazy_gettext('Roster lock'), validators=[Optional()]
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
        lazy_gettext('Title'),
        validators=[InputRequired(), Length(max=40)],
    )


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


class ManagedLogoUploadForm(LocalizedForm):
    file = FileField(
        lazy_gettext('File'),
        validators=[InputRequired()],
    )
    label = StringField(
        lazy_gettext('Name'),
        validators=[Optional(), Length(max=120)],
    )


class ManagedLogoLabelForm(LocalizedForm):
    label = StringField(
        lazy_gettext('Name'),
        validators=[InputRequired(), Length(max=120)],
    )


class SponsorLogoUploadForm(LocalizedForm):
    file = FileField(
        lazy_gettext('File'),
        validators=[InputRequired()],
    )
    label = StringField(
        lazy_gettext('Name'),
        validators=[Optional(), Length(max=120)],
    )
    target_url = StringField(
        lazy_gettext('Link URL'),
        validators=[Optional(), Length(max=500)],
    )


class SponsorLogoForm(LocalizedForm):
    label = StringField(
        lazy_gettext('Name'),
        validators=[InputRequired(), Length(max=120)],
    )
    target_url = StringField(
        lazy_gettext('Link URL'),
        validators=[Optional(), Length(max=500)],
    )


class TournamentWizardFormatForm(LocalizedForm):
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

    def set_category_choices(
        self, category_choices: list[tuple[str, str]]
    ) -> None:
        self.category_id.choices = category_choices

    def set_admin_user_choices(
        self, user_choices: list[tuple[str, str]]
    ) -> None:
        self.admin_user_ids.choices = user_choices


class TournamentWizardDetailsForm(LocalizedForm):
    slug = StringField(
        lazy_gettext('Slug'),
        validators=[
            InputRequired(),
            Length(max=60),
            Regexp(
                SLUG_REGEX,
                message=lazy_gettext(
                    'Lowercase letters, digits and hyphens are allowed.'
                ),
            ),
        ],
    )
    title = StringField(
        lazy_gettext('Title'), validators=[InputRequired(), Length(max=120)]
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
    rules_template_slug = SelectField(
        lazy_gettext('Rule template'),
        validators=[Optional()],
        choices=[('', '-')],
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

    def set_rules_template_choices(
        self, choices: list[tuple[str, str]]
    ) -> None:
        all_choices = [('', '-')]
        all_choices.extend(choices)
        self.rules_template_slug.choices = all_choices


class TournamentWizardScheduleForm(LocalizedForm):
    starts_at = DateTimeLocalField(
        lazy_gettext('Start'), validators=[Optional()]
    )
    visible_on_site = BooleanField(
        lazy_gettext('Visible on the website'), default=True
    )
    registration_open = BooleanField(lazy_gettext('Registration open'))
    registration_deadline = DateTimeLocalField(
        lazy_gettext('Registration deadline'), validators=[Optional()]
    )
    roster_lock_at = DateTimeLocalField(
        lazy_gettext('Roster lock'), validators=[Optional()]
    )
    checkin_open_at = DateTimeLocalField(
        lazy_gettext('Check-in starts'), validators=[Optional()]
    )
    checkin_close_at = DateTimeLocalField(
        lazy_gettext('Check-in ends'), validators=[Optional()]
    )


class TournamentRuleTemplateForm(LocalizedForm):
    slug = StringField(
        lazy_gettext('Slug'),
        validators=[
            InputRequired(),
            Length(max=120),
            Regexp(
                SLUG_REGEX,
                message=lazy_gettext(
                    'Lowercase letters, digits and hyphens are allowed.'
                ),
            ),
        ],
    )
    title = StringField(
        lazy_gettext('Title'),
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


class StageForm(LocalizedForm):
    type = SelectField(
        lazy_gettext('Stage type'),
        validators=[InputRequired()],
    )
    name = StringField(
        lazy_gettext('Name'), validators=[InputRequired(), Length(max=120)]
    )
    round_count = IntegerField(
        lazy_gettext('Round count'),
        validators=[Optional(), NumberRange(min=1, max=20)],
    )
    swiss_threshold = SelectField(
        lazy_gettext('Swiss threshold'),
        validators=[Optional()],
        choices=[('', '-')],
        coerce=_to_optional_int,
    )
    max_players_per_match = IntegerField(
        lazy_gettext('Maximum players per match'),
        validators=[Optional(), NumberRange(min=2, max=64)],
    )
    group_size = IntegerField(
        lazy_gettext('Group size'),
        validators=[Optional(), NumberRange(min=2, max=64)],
    )
    placement_points = TextAreaField(
        lazy_gettext('Placement points'),
        validators=[Optional(), Length(max=4000)],
    )
    points_per_kill = IntegerField(
        lazy_gettext('Points per kill'),
        validators=[Optional(), NumberRange(min=0, max=100)],
        default=1,
    )
    match_duration_minutes = IntegerField(
        lazy_gettext('Match duration (minutes)'),
        validators=[Optional(), NumberRange(min=1, max=240)],
    )
    max_matches_per_round = IntegerField(
        lazy_gettext('Maximum matches per round'),
        validators=[Optional(), NumberRange(min=1, max=256)],
    )
    break_between_rounds_minutes = IntegerField(
        lazy_gettext('Break between rounds (minutes)'),
        validators=[Optional(), NumberRange(min=0, max=240)],
    )
    result_report_mode = SelectField(
        lazy_gettext('Result submission mode'),
        validators=[Optional()],
        choices=list(RESULT_REPORT_MODE_LABELS.items()),
    )

    def __init__(
        self,
        *args,
        tournament_mode: TournamentMode | None = None,
        registration_mode: str | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.type.choices = build_stage_form_type_choices(
            tournament_mode, registration_mode
        )
        self.swiss_threshold.choices = [
            ('', '-'),
            (2, '2'),
            (3, '3'),
            (4, '4'),
        ]


class StageBuilderMainForm(LocalizedForm):
    generation_basis = SelectField(
        lazy_gettext('Generation basis'),
        validators=[InputRequired()],
    )
    main_stage_type = SelectField(
        lazy_gettext('Main stage type'),
        validators=[InputRequired()],
    )
    main_stage_size = SelectField(
        lazy_gettext('Main stage size'),
        validators=[InputRequired()],
    )
    max_players_per_match = SelectField(
        lazy_gettext('Maximum participants per match'),
        validators=[Optional()],
        choices=[('', '-')],
        coerce=_to_optional_int,
    )

    def __init__(
        self,
        *args,
        tournament_mode: TournamentMode | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.generation_basis.choices = [
            ('ready', lazy_gettext('Ready participants'))
        ]
        if tournament_mode == TournamentMode.ffa:
            self.main_stage_type.choices = [
                (
                    StageType.ffa_single_elimination.value,
                    'FFA Single Elimination',
                ),
            ]
        else:
            self.main_stage_type.choices = [
                (StageType.single_elimination.value, 'Single Elimination'),
                (StageType.double_elimination.value, 'Double Elimination'),
                (
                    StageType.double_elimination_double_grand_final.value,
                    'Double Elimination + Double Grand Final',
                ),
            ]
        self.main_stage_size.choices = [
            choice for choice in PARTICIPANT_LIMIT_CHOICES if choice[0]
        ]
        self.max_players_per_match.choices = FFA_MAX_PLAYERS_PER_MATCH_CHOICES


class StageBuilderPreliminaryForm(LocalizedForm):
    use_preliminary = BooleanField(
        lazy_gettext('Use preliminary round automatically if needed'),
        default=True,
    )
    preliminary_type = SelectField(
        lazy_gettext('Preliminary round format'),
        validators=[Optional()],
    )
    round_robin_builder_mode = SelectField(
        lazy_gettext('Round robin strategy'),
        validators=[Optional()],
    )
    round_robin_group_count = IntegerField(
        lazy_gettext('Group count (expert option)'),
        validators=[Optional(), NumberRange(min=2, max=128)],
    )
    swiss_threshold = SelectField(
        lazy_gettext('Swiss threshold'),
        validators=[Optional()],
        choices=[('', '-')],
        coerce=_to_optional_int,
    )

    def __init__(
        self,
        *args,
        tournament_mode: TournamentMode | None = None,
        main_stage_type: StageType | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        if tournament_mode == TournamentMode.ffa:
            self.preliminary_type.choices = [
                ('', '-'),
                (
                    StageType.ffa_single_elimination.value,
                    'FFA Single Elimination',
                ),
            ]
        else:
            self.preliminary_type.choices = [
                ('', '-'),
                (StageType.round_robin_groups.value, 'Round Robin Groups'),
                (StageType.swiss.value, 'Swiss'),
            ]
        self.round_robin_builder_mode.choices = [
            ('standard', lazy_gettext('Recommended default')),
            (
                'manual_group_count',
                lazy_gettext('Expert option: manual group count'),
            ),
        ]
        self.swiss_threshold.choices = [(2, '2'), (3, '3'), (4, '4')]


class StageBuilderTimingForm(LocalizedForm):
    match_duration_minutes = IntegerField(
        lazy_gettext('Match duration (minutes)'),
        validators=[Optional(), NumberRange(min=1, max=240)],
    )
    max_matches_per_round = IntegerField(
        lazy_gettext('Maximum matches per round'),
        validators=[Optional(), NumberRange(min=1, max=256)],
    )
    break_between_rounds_minutes = IntegerField(
        lazy_gettext('Break between rounds (minutes)'),
        validators=[Optional(), NumberRange(min=0, max=240)],
    )


class TeamCreationForm(LocalizedForm):
    name = StringField(
        lazy_gettext('Team name'), validators=[InputRequired(), Length(max=120)]
    )
    logo_file = FileField(
        lazy_gettext('Team logo file'),
        validators=[Optional()],
    )


class TeamJoinForm(LocalizedForm):
    invite_code = StringField(
        lazy_gettext('Invite code'),
        validators=[InputRequired(), Length(min=4, max=32)],
    )


class TeamMemberAddForm(LocalizedForm):
    screen_name = StringField(
        lazy_gettext('Display name'),
        validators=[InputRequired(), Length(min=3, max=40)],
    )


class AdminParticipantAddForm(LocalizedForm):
    screen_name = StringField(
        lazy_gettext('Display name'),
        validators=[InputRequired(), Length(min=3, max=40)],
    )


class AdminTeamCreateForm(LocalizedForm):
    name = StringField(
        lazy_gettext('Team name'),
        validators=[InputRequired(), Length(max=120)],
    )
    captain_screen_name = StringField(
        lazy_gettext('Team captain (display name)'),
        validators=[InputRequired(), Length(min=3, max=40)],
    )
    logo_file = FileField(
        lazy_gettext('Team logo file'),
        validators=[Optional()],
    )


class AdminTeamMemberAddForm(LocalizedForm):
    screen_name = StringField(
        lazy_gettext('Display name'),
        validators=[InputRequired(), Length(min=3, max=40)],
    )


class ParticipantStatusForm(LocalizedForm):
    status = SelectField(
        lazy_gettext('Status'),
        validators=[InputRequired()],
        choices=[
            (status.value, lazy_enum_label(status))
            for status in ADMIN_SETTABLE_PARTICIPANT_STATUSES
        ],
    )


class ParticipantSeedForm(LocalizedForm):
    seed = IntegerField(
        lazy_gettext('Seed'),
        validators=[InputRequired(), NumberRange(min=1, max=2048)],
    )


def _match_points_field(label) -> IntegerField:
    return IntegerField(
        label, validators=[InputRequired(), NumberRange(min=0, max=999)]
    )


def _idempotency_key_field() -> StringField:
    return StringField(
        lazy_gettext('Idempotency key'),
        validators=[Optional(), Length(min=8, max=120)],
    )


def _match_comment_field() -> StringField:
    return StringField(
        lazy_gettext('Comment'), validators=[Optional(), Length(max=500)]
    )


class MatchResultForm(LocalizedForm):
    slot_1_points = _match_points_field(lazy_gettext('Points slot 1'))
    slot_2_points = _match_points_field(lazy_gettext('Points slot 2'))
    idempotency_key = _idempotency_key_field()
    comment = _match_comment_field()


class MatchScoreReportForm(LocalizedForm):
    slot_1_points = _match_points_field(lazy_gettext('Points team 1'))
    slot_2_points = _match_points_field(lazy_gettext('Points team 2'))
    idempotency_key = _idempotency_key_field()
    comment = _match_comment_field()


class MatchChatMessageForm(LocalizedForm):
    body = StringField(
        lazy_gettext('Message'),
        validators=[InputRequired(), Length(min=1, max=2000)],
    )


class MatchScheduleForm(LocalizedForm):
    scheduled_at = DateTimeLocalField(
        lazy_gettext('Scheduled for'),
        validators=[InputRequired()],
    )
    comment = StringField(
        lazy_gettext('Comment'),
        validators=[InputRequired(), Length(max=500)],
    )


class MatchDisputeForm(LocalizedForm):
    reason_code = SelectField(
        lazy_gettext('Reason code'),
        validators=[InputRequired()],
        choices=MATCH_DISPUTE_REASON_CODE_CHOICES,
    )
    comment = StringField(
        lazy_gettext('Comment'),
        validators=[InputRequired(), Length(max=500)],
    )


class MatchWalkoverForm(LocalizedForm):
    winner_slot = IntegerField(
        lazy_gettext('Winner slot'),
        validators=[InputRequired(), NumberRange(min=1, max=64)],
    )
    idempotency_key = _idempotency_key_field()
    comment = StringField(
        lazy_gettext('Comment'),
        validators=[InputRequired(), Length(max=500)],
    )


class ParticipantDisqualifyForm(LocalizedForm):
    reason_code = SelectField(
        lazy_gettext('Reason code'),
        validators=[InputRequired()],
        choices=PARTICIPANT_DISQUALIFY_REASON_CODE_CHOICES,
    )
    comment = StringField(
        lazy_gettext('Comment'),
        validators=[InputRequired(), Length(max=500)],
    )
