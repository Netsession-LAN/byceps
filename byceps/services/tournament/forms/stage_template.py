"""
byceps.services.tournament.forms.stage_template
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The fields stage templates ask for, and the form built from them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import lazy_gettext
from wtforms import BooleanField, IntegerField, SelectField, TextAreaField
from wtforms.validators import InputRequired, Length, NumberRange, Optional

from byceps.services.tournament.enum_labels import stage_type_display_name
from byceps.services.tournament.models import GrandFinal, StageType
from byceps.services.tournament.stage_builder_settings import (
    STAGE_BUILDER_MAIN_STAGE_SIZES,
)
from byceps.util.l10n import LocalizedForm

from ._common import swiss_threshold_choices, _to_optional_int


FFA_PLAYERS_PER_MATCH_CHOICES = [
    (count, str(count)) for count in [*range(2, 17), 20, 24, 32, 48, 64]
]

FLATOUT2_PLAYERS_PER_MATCH_CHOICES = [
    (count, str(count)) for count in (6, 7, 8)
]


def main_stage_size_field() -> SelectField:
    return SelectField(
        lazy_gettext('Main stage size'),
        validators=[InputRequired()],
        choices=[
            (str(size), str(size))
            for size in sorted(STAGE_BUILDER_MAIN_STAGE_SIZES)
        ],
    )


def grand_final_field() -> SelectField:
    return SelectField(
        lazy_gettext('Grand final'),
        validators=[Optional()],
        choices=[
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
        ],
        default=GrandFinal.single.value,
    )


def main_stage_type_field() -> SelectField:
    return SelectField(
        lazy_gettext('Main stage type'),
        validators=[InputRequired()],
        choices=[
            (stage_type.value, stage_type_display_name(stage_type))
            for stage_type in (
                StageType.single_elimination,
                StageType.double_elimination,
            )
        ],
        default=StageType.single_elimination.value,
    )


def group_count_field() -> IntegerField:
    return IntegerField(
        lazy_gettext('Group count'),
        validators=[Optional(), NumberRange(min=2, max=128)],
    )


def swiss_threshold_field() -> SelectField:
    return SelectField(
        lazy_gettext('Swiss threshold'),
        validators=[InputRequired()],
        choices=swiss_threshold_choices(),
        coerce=_to_optional_int,
        default=3,
    )


def players_per_match_field(choices: list[tuple[int, str]]) -> SelectField:
    return SelectField(
        lazy_gettext('Maximum participants per match'),
        validators=[InputRequired()],
        choices=choices,
        coerce=_to_optional_int,
        default=8,
    )


def use_preliminary_field() -> BooleanField:
    return BooleanField(
        lazy_gettext('Use preliminary round automatically if needed'),
        default=True,
    )


def placement_points_field() -> TextAreaField:
    return TextAreaField(
        lazy_gettext('Placement points'),
        validators=[InputRequired(), Length(max=4000)],
    )


def stage_template_form_class(fields: dict[str, Any]) -> type[LocalizedForm]:
    """Return a form class with the template's fields."""
    return type('StageTemplateForm', (LocalizedForm,), dict(fields))
