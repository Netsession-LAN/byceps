"""
byceps.services.tournament.divisions.blueprints.admin.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import lazy_gettext, to_utc
from wtforms import DateTimeLocalField, IntegerField, StringField
from wtforms.validators import InputRequired, Length, NumberRange, Optional

from byceps.services.tournament.blueprints.admin.datetime_fields import (
    serialize_utc_as_local,
)
from byceps.services.tournament.divisions.division_service import (
    MAX_NAME_LENGTH,
)
from byceps.services.tournament.divisions.models import (
    Division,
    DivisionFields,
)
from byceps.util.l10n import LocalizedForm


class DivisionForm(LocalizedForm):
    name = StringField(
        lazy_gettext('Name'),
        validators=[InputRequired(), Length(max=MAX_NAME_LENGTH)],
    )
    participant_limit = IntegerField(
        lazy_gettext('Participant limit'),
        validators=[Optional(), NumberRange(min=1, max=9999)],
    )
    starts_at = DateTimeLocalField(
        lazy_gettext('Start'), validators=[Optional()]
    )
    checkin_open_at = DateTimeLocalField(
        lazy_gettext('Check-in starts'), validators=[Optional()]
    )
    checkin_close_at = DateTimeLocalField(
        lazy_gettext('Check-in ends'), validators=[Optional()]
    )

    def to_fields(self) -> DivisionFields:
        return DivisionFields(
            name=self.name.data or '',
            participant_limit=self.participant_limit.data,
            starts_at=_utc_or_none(self.starts_at.data),
            checkin_open_at=_utc_or_none(self.checkin_open_at.data),
            checkin_close_at=_utc_or_none(self.checkin_close_at.data),
        )


def build_update_form(division: Division) -> DivisionForm:
    return DivisionForm(
        data={
            'name': division.name,
            'participant_limit': division.participant_limit,
            'starts_at': _local(division.starts_at),
            'checkin_open_at': _local(division.checkin_open_at),
            'checkin_close_at': _local(division.checkin_close_at),
        }
    )


def _utc_or_none(value: datetime | None) -> datetime | None:
    return to_utc(value) if value is not None else None


def _local(value: datetime | None) -> datetime | None:
    local = serialize_utc_as_local(value)
    return datetime.fromisoformat(local) if local is not None else None
