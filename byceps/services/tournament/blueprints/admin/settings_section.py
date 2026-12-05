"""
byceps.services.tournament.blueprints.admin.settings_section
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What a section of the settings tab consists of (see `settings_sections`).

Each section has its own small form. Saving it changes only the fields
of that section: the stored field values of the tournament are read,
the section's changes are applied, and the whole is stored with the
same service as always (validation, locks, audit log).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from flask_babel import to_user_timezone, to_utc

from byceps.services.tournament.models import RegistrationMode
from byceps.util.result import Result


@dataclass(frozen=True, kw_only=True)
class SectionChanges:
    """The changed field values of a section, and what else to store."""

    values: dict[str, Any]
    category_id: Any = None
    admin_user_ids: set[Any] | None = None
    messages: list[str] = field(default_factory=list)


@dataclass(frozen=True, kw_only=True)
class SettingsSection:
    name: str
    label: Callable[[], str]
    form_class: type
    # `(tournament, context) -> dict`: the form data of the stored values
    form_data: Callable[[Any, dict[str, Any]], dict[str, Any]]
    # `(form, party_id, tournament) -> None`: choices, fields not shown
    prepare: Callable[[Any, Any, Any], None]
    # `(form, tournament) -> Result`: the changes, or an error message
    parse: Callable[[Any, Any], Result[SectionChanges, str]]
    # `(party_id) -> bool`: whether the section is offered at all
    is_offered: Callable[[Any], bool] = lambda party_id: True


def local_or_none(value: datetime | None) -> datetime | None:
    """Show a stored UTC time in the user's time zone.

    The `datetime-local` fields are read as local time when submitted,
    so they must show local time, too.
    """
    if value is None:
        return None

    return to_user_timezone(value).replace(tzinfo=None)


def utc_or_none(value: datetime | None) -> datetime | None:
    return to_utc(value) if value is not None else None


def is_solo(tournament: Any) -> bool:
    return tournament.registration_mode == RegistrationMode.solo


def stored_times(tournament: Any) -> dict[str, datetime | None]:
    """The stored times in the user's time zone, for validators that
    compare with times of other sections."""
    return {
        name: local_or_none(getattr(tournament, name))
        for name in (
            'starts_at',
            'registration_deadline',
            'roster_lock_at',
            'checkin_open_at',
            'checkin_close_at',
        )
    }
