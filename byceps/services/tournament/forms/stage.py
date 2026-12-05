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
)
from byceps.services.tournament.models import (
    GrandFinal,
    TournamentMode,
)
from byceps.services.tournament.stage_form_choices import (
    build_stage_form_type_choices,
)
from byceps.util.l10n import LocalizedForm

from ._common import (
    swiss_threshold_choices,
    validate_flatout2_heat_size,
    _to_optional_int,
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
