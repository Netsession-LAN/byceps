"""
byceps.services.tournament.forms.tournament_fields
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Fields of a tournament, shared by the page to create a tournament and
the sections of its settings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    DateTimeLocalField,
    IntegerField,
    RadioField,
    SelectField,
    StringField,
)
from wtforms.validators import InputRequired, Length, NumberRange, Optional

from byceps.services.tournament.enum_labels import lazy_enum_label
from byceps.services.tournament.models import RegistrationMode, TournamentMode

from ._common import (
    _TITLE_LABEL,
    validate_registration_deadline_order,
)


def title_field() -> StringField:
    return StringField(
        _TITLE_LABEL, validators=[InputRequired(), Length(max=120)]
    )


def game_field() -> StringField:
    return StringField(
        lazy_gettext('Game'), validators=[Optional(), Length(max=120)]
    )


def category_field() -> SelectField:
    return SelectField(
        lazy_gettext('Category'), validators=[InputRequired()], choices=[]
    )


def starts_at_field(*extra_validators) -> DateTimeLocalField:
    return DateTimeLocalField(
        lazy_gettext('Start'), validators=[Optional(), *extra_validators]
    )


def mode_field() -> RadioField:
    return RadioField(
        lazy_gettext('Mode'),
        validators=[InputRequired()],
        choices=[
            (
                TournamentMode.duel.value,
                lazy_gettext('Duel (one against one)'),
            ),
            (TournamentMode.ffa.value, lazy_enum_label(TournamentMode.ffa)),
        ],
        default=TournamentMode.duel.value,
    )


def registration_mode_field() -> RadioField:
    return RadioField(
        lazy_gettext('Participants'),
        validators=[InputRequired()],
        choices=[
            (
                RegistrationMode.solo.value,
                lazy_enum_label(RegistrationMode.solo),
            ),
            (
                RegistrationMode.team.value,
                lazy_enum_label(RegistrationMode.team),
            ),
        ],
        default=RegistrationMode.solo.value,
    )


def team_size_field(default: int) -> SelectField:
    return SelectField(
        lazy_gettext('Team size'),
        validators=[InputRequired()],
        choices=[(str(size), str(size)) for size in range(1, 21)],
        coerce=int,
        default=default,
    )


def participant_limit_field() -> IntegerField:
    return IntegerField(
        lazy_gettext('Places'),
        validators=[Optional(), NumberRange(min=2, max=100000)],
    )


def registration_deadline_field() -> DateTimeLocalField:
    return DateTimeLocalField(
        lazy_gettext('Registration deadline'),
        validators=[Optional(), validate_registration_deadline_order],
    )
