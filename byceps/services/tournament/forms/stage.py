"""
byceps.services.tournament.forms.stage
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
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

from byceps.services.tournament.enum_labels import (
    RESULT_REPORT_MODE_LABELS,
    stage_type_display_name,
)
from byceps.services.tournament.models import (
    GrandFinal,
    StageFamily,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.stage_form_choices import (
    build_stage_form_type_choices,
)
from byceps.services.tournament.stage_builder_options import (
    get_preliminary_options,
)
from byceps.services.tournament.stage_pairs import get_preliminary_stage_types
from byceps.util.l10n import LocalizedForm

from ._common import (
    swiss_threshold_choices,
    validate_flatout2_heat_size,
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


GRAND_FINAL_CHOICES = [
    (
        GrandFinal.single.value,
        lazy_gettext('Single: one grand final match'),
    ),
    (
        GrandFinal.double.value,
        lazy_gettext(
            'Double: a second grand final if the participant from the '
            'loser bracket wins the first one'
        ),
    ),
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
    grand_final = SelectField(
        lazy_gettext('Grand final'),
        validators=[Optional()],
        choices=GRAND_FINAL_CHOICES,
        default=GrandFinal.single.value,
    )
    include_consolation_final = BooleanField(
        lazy_gettext('Match for 3rd place'), default=True
    )
    swiss_threshold = SelectField(
        lazy_gettext('Swiss threshold'),
        validators=[Optional()],
        choices=[('', '-')],
        coerce=_to_optional_int,
    )
    max_players_per_match = IntegerField(
        lazy_gettext('Maximum players per match'),
        validators=[
            Optional(),
            NumberRange(min=2, max=64),
            validate_flatout2_heat_size,
        ],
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
    accept_report_after_deadline = BooleanField(
        lazy_gettext('Accept an unanswered report after the deadline')
    )
    completed_result_contestable = BooleanField(
        lazy_gettext('Participants may contest a completed result')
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
        self.swiss_threshold.choices = [('', '-'), *swiss_threshold_choices()]


class StageBuilderMainForm(LocalizedForm):
    generation_basis = SelectField(
        lazy_gettext('Generation basis'),
        validators=[InputRequired()],
    )
    main_stage_type = SelectField(
        lazy_gettext('Main stage type'),
        validators=[InputRequired()],
    )
    grand_final = SelectField(
        lazy_gettext('Grand final'),
        validators=[Optional()],
        choices=GRAND_FINAL_CHOICES,
        default=GrandFinal.single.value,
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
            self.preliminary_type.choices = [('', '-')] + [
                (stage_type.value, stage_type_display_name(stage_type))
                for stage_type in get_preliminary_stage_types(StageFamily.duel)
            ]
        self.round_robin_builder_mode.choices = [
            ('standard', lazy_gettext('Recommended default')),
            (
                'manual_group_count',
                lazy_gettext('Expert option: manual group count'),
            ),
        ]
        self.swiss_threshold.choices = swiss_threshold_choices()


def stage_builder_preliminary_form_class() -> type[StageBuilderPreliminaryForm]:
    """Return the form with a field for every option that extensions
    add to a preliminary round type (see `stage_builder_options`)."""
    options = get_preliminary_options()
    if not options:
        return StageBuilderPreliminaryForm

    fields = {option.name: option.make_field() for option in options}
    return type(
        'StageBuilderPreliminaryFormWithOptions',
        (StageBuilderPreliminaryForm,),
        fields,
    )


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
