"""
byceps.services.tournament.forms.logo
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
