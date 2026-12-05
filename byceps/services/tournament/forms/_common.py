"""
byceps.services.tournament.forms._common
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from flask_babel import lazy_gettext
from wtforms.validators import ValidationError

from byceps.services.tournament.models import RegistrationMode


SLUG_REGEX = re.compile(r'^[a-z0-9-]+$')

_SLUG_FORMAT_MESSAGE = lazy_gettext(
    'Lowercase letters, digits and hyphens are allowed.'
)

_DISPLAY_NAME_LABEL = lazy_gettext('Display name')
_TITLE_LABEL = lazy_gettext('Title')
_COMMENT_LABEL = lazy_gettext('Comment')

TEAM_ONLY_REGISTRATION_MODES = {
    RegistrationMode.team_captain_managed,
    RegistrationMode.team_preformed_only,
}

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


def validate_registration_deadline_order(form, field) -> None:
    """Require registration deadline <= start, if both are set."""
    registration_deadline = field.data
    starts_at = form.starts_at.data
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

    registration_deadline = form.registration_deadline.data
    if (
        registration_deadline is not None
        and roster_lock_at < registration_deadline
    ):
        raise ValidationError(
            lazy_gettext(
                'The roster lock must not be before the registration deadline.'
            )
        )

    starts_at = form.starts_at.data
    if starts_at is not None and roster_lock_at > starts_at:
        raise ValidationError(
            lazy_gettext('The roster lock must not be after the start.')
        )
