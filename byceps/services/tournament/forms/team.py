"""
byceps.services.tournament.forms.team
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    FileField,
    StringField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    Optional,
)

from byceps.util.l10n import LocalizedForm

from ._common import _DISPLAY_NAME_LABEL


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
        _DISPLAY_NAME_LABEL,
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
        _DISPLAY_NAME_LABEL,
        validators=[InputRequired(), Length(min=3, max=40)],
    )
