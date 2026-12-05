"""
byceps.services.tournament.forms._common
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from flask_babel import lazy_gettext
from wtforms.validators import ValidationError

from byceps.services.tournament.checkin_time_rules import (
    get_checkin_times_error,
)
from byceps.services.tournament.models import RegistrationMode, StageType
from byceps.services.tournament.swiss_thresholds import (
    get_swiss_min_participant_count,
)


SLUG_REGEX = re.compile(r'^[a-z0-9-]+$')

_SLUG_FORMAT_MESSAGE = lazy_gettext(
    'Lowercase letters, digits and hyphens are allowed.'
)

_DISPLAY_NAME_LABEL = lazy_gettext('Display name')
_TITLE_LABEL = lazy_gettext('Title')
_COMMENT_LABEL = lazy_gettext('Comment')

TEAM_ONLY_REGISTRATION_MODES = {RegistrationMode.team}

PARTICIPANT_LIMIT_CHOICES = [
    ('', '-'),
    ('8', '8'),
    ('16', '16'),
    ('32', '32'),
    ('64', '64'),
    ('128', '128'),
    ('256', '256'),
    ('512', '512'),
    ('1024', '1024'),
]

SUBSTITUTE_COUNT_CHOICES = [(str(count), str(count)) for count in range(0, 21)]


def _to_optional_int(value: str | int | None) -> int | None:
    if isinstance(value, int):
        return value

    if value is None:
        return None

    stripped = str(value).strip()
    if not stripped:
        return None

    return int(stripped)


def other_time(form, name: str):
    """Return the time of another field of the form or, if the form
    does not have that field, the stored time (`form.stored_times`)."""
    if name in form:
        return form[name].data

    return getattr(form, 'stored_times', {}).get(name)


def validate_registration_deadline_order(form, field) -> None:
    """Require registration deadline <= start, if both are set."""
    registration_deadline = field.data
    starts_at = other_time(form, 'starts_at')
    if (
        registration_deadline is not None
        and starts_at is not None
        and registration_deadline > starts_at
    ):
        raise ValidationError(
            lazy_gettext(
                'The registration deadline must not be after the start.'
            )
        )


def validate_roster_lock_order(form, field) -> None:
    """Require registration deadline <= roster lock <= start, as far as
    these times are set."""
    roster_lock_at = field.data
    if roster_lock_at is None:
        return

    registration_deadline = other_time(form, 'registration_deadline')
    if (
        registration_deadline is not None
        and roster_lock_at < registration_deadline
    ):
        raise ValidationError(
            lazy_gettext(
                'The roster lock must not be before the registration deadline.'
            )
        )

    starts_at = other_time(form, 'starts_at')
    if starts_at is not None and roster_lock_at > starts_at:
        raise ValidationError(
            lazy_gettext('The roster lock must not be after the start.')
        )


def validate_start_after_stored_times(form, field) -> None:
    """Require the stored registration deadline, roster lock and
    check-in to lie before the start (for a form with the start only)."""
    starts_at = field.data
    if starts_at is None:
        return

    deadline = other_time(form, 'registration_deadline')
    if deadline is not None and deadline > starts_at:
        raise ValidationError(
            lazy_gettext(
                'The registration deadline must not be after the start.'
            )
        )

    roster_lock_at = other_time(form, 'roster_lock_at')
    if roster_lock_at is not None and roster_lock_at > starts_at:
        raise ValidationError(
            lazy_gettext('The roster lock must not be after the start.')
        )

    error = get_checkin_times_error(
        other_time(form, 'checkin_open_at'),
        other_time(form, 'checkin_close_at'),
        starts_at,
    )
    if error is not None:
        raise ValidationError(error)


def validate_checkin_order(form, field) -> None:
    """Require check-in start < check-in end <= start, as far as these
    times are set."""
    error = get_checkin_times_error(
        other_time(form, 'checkin_open_at'),
        field.data,
        other_time(form, 'starts_at'),
    )
    if error is not None:
        raise ValidationError(error)


def swiss_threshold_choices() -> list[tuple[int, str]]:
    """The thresholds, each with the smallest number of participants
    that fills its rounds."""
    return [
        (
            threshold,
            lazy_gettext(
                '%(threshold)s (from %(count)s participants)',
                threshold=threshold,
                count=get_swiss_min_participant_count(threshold),
            ),
        )
        for threshold in (2, 3, 4)
    ]


def validate_flatout2_heat_size(form, field) -> None:
    """FlatOut 2 needs 6 to 8 players per race: three advance from each."""
    if form.type.data != StageType.ffa_flatout2_single_elimination.value:
        return
    if field.data is not None and not 6 <= field.data <= 8:
        raise ValidationError(
            lazy_gettext('FlatOut 2 requires 6 to 8 players per match.')
        )
