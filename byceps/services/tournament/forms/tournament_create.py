"""
byceps.services.tournament.forms.tournament_create
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The form to create a tournament: only what is needed to start; the
other settings are preset and can be changed in the settings of the
tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import RadioField, StringField
from wtforms.validators import InputRequired, Length, Optional, Regexp

from byceps.util.l10n import LocalizedForm

from ._common import _SLUG_FORMAT_MESSAGE, SLUG_REGEX
from .tournament_fields import (
    category_field,
    game_field,
    participant_limit_field,
    registration_mode_field,
    starts_at_field,
    team_size_field,
    title_field,
)


class TournamentCreateForm(LocalizedForm):
    title = title_field()
    game = game_field()
    category_id = category_field()
    starts_at = starts_at_field()
    registration_mode = registration_mode_field()
    team_size = team_size_field(default=2)
    participant_limit = participant_limit_field()
    # the stage template the structure is created with; it determines
    # the mode (duel or FFA)
    structure_template = RadioField(
        lazy_gettext('Format'), validators=[InputRequired()]
    )
    slug = StringField(
        lazy_gettext('Slug'),
        validators=[
            Optional(),
            Length(max=60),
            Regexp(SLUG_REGEX, message=_SLUG_FORMAT_MESSAGE),
        ],
    )

    def set_category_choices(
        self, category_choices: list[tuple[str, str]]
    ) -> None:
        self.category_id.choices = category_choices

    def set_structure_template_choices(
        self, choices: list[tuple[str, str]]
    ) -> None:
        self.structure_template.choices = choices
