"""
byceps.services.tournament.forms.match
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import lazy_gettext
from wtforms import (
    DateTimeLocalField,
    IntegerField,
    SelectField,
    StringField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    NumberRange,
    Optional,
)

from byceps.util.l10n import LocalizedForm

from ._common import _COMMENT_LABEL


MATCH_DISPUTE_REASON_CODE_CHOICES = [
    ('admin_dispute', lazy_gettext('Administrative dispute')),
    ('score_conflict', lazy_gettext('Result conflict')),
    ('rules_issue', lazy_gettext('Rules issue')),
    ('technical_issue', lazy_gettext('Technical problem')),
    ('no_show_claim', lazy_gettext('No-show')),
    ('other', lazy_gettext('Other')),
]


def _match_points_field(label) -> IntegerField:
    return IntegerField(
        label, validators=[InputRequired(), NumberRange(min=0, max=999)]
    )


def _idempotency_key_field() -> StringField:
    return StringField(
        lazy_gettext('Idempotency key'),
        validators=[Optional(), Length(min=8, max=120)],
    )


def _match_comment_field() -> StringField:
    return StringField(_COMMENT_LABEL, validators=[Optional(), Length(max=500)])


class MatchResultForm(LocalizedForm):
    slot_1_points = _match_points_field(lazy_gettext('Points slot 1'))
    slot_2_points = _match_points_field(lazy_gettext('Points slot 2'))
    idempotency_key = _idempotency_key_field()
    comment = _match_comment_field()


class MatchScoreReportForm(LocalizedForm):
    slot_1_points = _match_points_field(lazy_gettext('Points team 1'))
    slot_2_points = _match_points_field(lazy_gettext('Points team 2'))
    idempotency_key = _idempotency_key_field()
    comment = _match_comment_field()


class MatchChatMessageForm(LocalizedForm):
    body = StringField(
        lazy_gettext('Message'),
        validators=[InputRequired(), Length(min=1, max=2000)],
    )


class MatchScheduleForm(LocalizedForm):
    scheduled_at = DateTimeLocalField(
        lazy_gettext('Scheduled for'),
        validators=[InputRequired()],
    )
    comment = StringField(
        _COMMENT_LABEL,
        validators=[InputRequired(), Length(max=500)],
    )


class MatchDisputeForm(LocalizedForm):
    reason_code = SelectField(
        lazy_gettext('Reason code'),
        validators=[InputRequired()],
        choices=MATCH_DISPUTE_REASON_CODE_CHOICES,
    )
    comment = StringField(
        _COMMENT_LABEL,
        validators=[InputRequired(), Length(max=500)],
    )


class MatchWalkoverForm(LocalizedForm):
    winner_slot = IntegerField(
        lazy_gettext('Winner slot'),
        validators=[InputRequired(), NumberRange(min=1, max=64)],
    )
    idempotency_key = _idempotency_key_field()
    comment = StringField(
        _COMMENT_LABEL,
        validators=[InputRequired(), Length(max=500)],
    )
