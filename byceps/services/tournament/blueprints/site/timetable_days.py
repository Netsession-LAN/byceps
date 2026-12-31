"""
byceps.services.tournament.blueprints.site.timetable_days
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Days of the timetable in the time zone of the installation.

Times are stored in UTC. A day, though, begins and ends at midnight
local time (the time zone Flask-Babel uses for every time shown), so a
round at 00:30 belongs to the new day, and "today" changes at local
midnight.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from flask_babel import to_user_timezone, to_utc


def get_local_day(value: datetime) -> date:
    """Return the local day of a (naive, UTC) point in time."""
    return to_user_timezone(value).date()


def get_local_today() -> date:
    return get_local_day(datetime.utcnow())


def get_local_day_bounds(day: date) -> tuple[datetime, datetime]:
    """Return the start of the local day and of the next one, as naive
    UTC points in time."""
    starts_at = to_utc(datetime.combine(day, time.min)).replace(tzinfo=None)
    next_day = day + timedelta(days=1)
    ends_at = to_utc(datetime.combine(next_day, time.min)).replace(tzinfo=None)
    return starts_at, ends_at


def get_local_days(starts_at: datetime, ends_at: datetime) -> list[date]:
    """Return the local days from the one of `starts_at` to the one of
    `ends_at`."""
    day = get_local_day(starts_at)
    end_day = get_local_day(ends_at)
    days: list[date] = []
    while day <= end_day:
        days.append(day)
        day += timedelta(days=1)
    return days
