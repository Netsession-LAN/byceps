"""
byceps.services.tournament.blueprints.site.timetable_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime
from typing import Any

from flask_babel import format_date

from byceps.services.tournament.tournament_service import (
    get_tournaments_for_party,
)

from .timetable_agenda_days import _build_agenda_days
from .timetable_days import get_local_days, get_local_today
from .timetable_tournament_agenda import (
    _collect_tournament_agenda,
    TimetableAxis,
)


def build_party_timetable(
    party, *, selected_day_iso: str | None = None
) -> dict[str, Any]:
    tournaments = _get_sorted_party_tournaments(party)
    agenda_items_by_day, unscheduled_tournaments = _collect_agenda(
        party, tournaments
    )

    # The days of the party, and those with rounds outside of them.
    days = sorted(
        set(get_local_days(party.starts_at, party.ends_at))
        | set(agenda_items_by_day)
    )
    selected_day = _resolve_timetable_selected_day(days, selected_day_iso)
    view_mode = 'global' if selected_day is None else 'day'

    available_days = _build_available_days(days)

    agenda_days = _build_agenda_days(days, selected_day, agenda_items_by_day)

    return {
        'view_mode': view_mode,
        'selected_day': selected_day,
        'available_days': available_days,
        'available_day_count': len(available_days),
        'agenda_days': agenda_days,
        'unscheduled_tournaments': sorted(
            unscheduled_tournaments,
            key=lambda item: item['tournament'].title.lower(),
        ),
        'unscheduled_match_total': sum(
            item['unscheduled_match_count'] for item in unscheduled_tournaments
        ),
        'item_count': sum(len(day['items']) for day in agenda_days),
        'tournament_count': len(tournaments),
    }


def _collect_agenda(
    party, tournaments
) -> tuple[dict[date, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Collect the rounds of all tournaments by local day, also those
    outside of the days of the party."""
    axis = TimetableAxis(starts_at=datetime.min, ends_at=datetime.max)
    agenda_items_by_day: dict[date, list[dict[str, Any]]] = defaultdict(list)
    unscheduled_tournaments: list[dict[str, Any]] = []
    for tournament in tournaments:
        _collect_tournament_agenda(
            party,
            tournament,
            axis,
            agenda_items_by_day,
            unscheduled_tournaments,
        )
    return agenda_items_by_day, unscheduled_tournaments


def _get_sorted_party_tournaments(party) -> list:
    return sorted(
        get_tournaments_for_party(party.id, visible_on_site=True),
        key=lambda tournament: (
            tournament.starts_at or datetime.max,
            tournament.title.lower(),
        ),
    )


def _build_available_days(party_days: list[date]) -> list[dict[str, Any]]:
    return [
        {
            'date': day,
            'iso': day.isoformat(),
            'label': format_date(day, 'EEE d.M'),
        }
        for day in party_days
    ]


def _resolve_timetable_selected_day(
    days: list[date], selected_day_iso: str | None
) -> date | None:
    if selected_day_iso:
        try:
            selected_day = date.fromisoformat(selected_day_iso)
        except ValueError:
            selected_day = None
        if selected_day in days:
            return selected_day

    today = get_local_today()
    if today in days:
        return today

    return None
