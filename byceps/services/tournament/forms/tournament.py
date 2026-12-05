"""
byceps.services.tournament.forms.tournament
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    IntegerField,
    SelectField,
    StringField,
    TextAreaField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    NumberRange,
    Regexp,
)

from byceps.services.tournament.models import (
    RuleTemplateBodyFormat,
)
from byceps.util.l10n import LocalizedForm

from ._common import (
    _TITLE_LABEL,
    _SLUG_FORMAT_MESSAGE,
    SLUG_REGEX,
)


class TournamentCategoryForm(LocalizedForm):
    title = StringField(
        _TITLE_LABEL,
        validators=[InputRequired(), Length(max=40)],
    )


class TournamentRuleTemplateForm(LocalizedForm):
    slug = StringField(
        lazy_gettext('Slug'),
        validators=[
            InputRequired(),
            Length(max=120),
            Regexp(
                SLUG_REGEX,
                message=_SLUG_FORMAT_MESSAGE,
            ),
        ],
    )
    title = StringField(
        _TITLE_LABEL,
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
