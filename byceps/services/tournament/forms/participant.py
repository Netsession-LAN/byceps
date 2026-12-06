"""
byceps.services.tournament.forms.participant
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    IntegerField,
    SelectField,
    StringField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    NumberRange,
)

from byceps.services.tournament.domain_service import (
    ADMIN_SETTABLE_PARTICIPANT_STATUSES,
)
from byceps.services.tournament.enum_labels import lazy_enum_label
from byceps.util.l10n import LocalizedForm

from ._common import _COMMENT_LABEL, _DISPLAY_NAME_LABEL


PARTICIPANT_DISQUALIFY_REASON_CODE_CHOICES = [
    ('admin_disqualification', lazy_gettext('Administrative disqualification')),
    ('rules_violation', lazy_gettext('Rules violation')),
    ('cheating', lazy_gettext('Cheating')),
    ('no_show', lazy_gettext('Did not show up')),
    ('unsportsmanlike_conduct', lazy_gettext('Unsporting behavior')),
    ('other', lazy_gettext('Other')),
]


class AdminParticipantAddForm(LocalizedForm):
    screen_name = StringField(
        _DISPLAY_NAME_LABEL,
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


class ParticipantDisqualifyForm(LocalizedForm):
    reason_code = SelectField(
        lazy_gettext('Reason code'),
        validators=[InputRequired()],
        choices=PARTICIPANT_DISQUALIFY_REASON_CODE_CHOICES,
    )
    comment = StringField(
        _COMMENT_LABEL,
        validators=[InputRequired(), Length(max=500)],
    )
