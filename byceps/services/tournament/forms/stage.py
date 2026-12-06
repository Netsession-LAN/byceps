"""
byceps.services.tournament.forms.stage
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    BooleanField,
    IntegerField,
    SelectField,
    StringField,
    TextAreaField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    NumberRange,
    Optional,
)

from byceps.services.tournament.enum_labels import RESULT_REPORT_MODE_LABELS
from byceps.services.tournament.models import (
    StageType,
    TournamentMode,
)
from byceps.services.tournament.stage_form_choices import (
    build_stage_form_type_choices,
)
from byceps.util.l10n import LocalizedForm

from ._common import (
    _to_optional_int,
    PARTICIPANT_LIMIT_CHOICES,
)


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
