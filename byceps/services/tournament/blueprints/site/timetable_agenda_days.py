"""
byceps.services.tournament.blueprints.site.timetable_agenda_days
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Agenda days and their time slots of the party timetable.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any

from flask_babel import format_datetime, gettext


def _build_agenda_days(
    party_days: list[date],
    selected_day: date | None,
    agenda_items_by_day: dict[date, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    agenda_days: list[dict[str, Any]] = []
    days_for_agenda = [selected_day] if selected_day is not None else party_days
    today = datetime.utcnow().date()
    for day in days_for_agenda:
        items = _sort_agenda_items(agenda_items_by_day.get(day, []))
        if selected_day is None and not items:
            continue

        agenda_days.append(_build_agenda_day(day, items, today))
    return agenda_days


def _sort_agenda_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        items,
        key=lambda item: (
            item['starts_at'],
            item['tournament'].title.lower(),
            item['stage_name'].lower(),
            item['round_no'],
        ),
    )


def _build_agenda_day(
    day: date, items: list[dict[str, Any]], today: date
) -> dict[str, Any]:
    slots = _build_agenda_slots(items)

    return {
        'date': day,
        'label': format_datetime(datetime.combine(day, time.min), 'EEEE d.M'),
        'is_today': day == today,
        'items': items,
        'item_count': len(items),
        'slots': slots,
        'slot_count': len(slots),
        'tournament_count': len({item['tournament'].id for item in items}),
        'parallel_slot_count': sum(1 for slot in slots if slot['is_parallel']),
    }


@dataclass(kw_only=True)
class _AgendaSlotItems:
    items: list[dict[str, Any]]
    starts_at: datetime
    ends_at: datetime


def _build_agenda_slots(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        _build_agenda_slot(slot_items)
        for slot_items in _group_overlapping_items(items)
    ]


def _group_overlapping_items(
    items: list[dict[str, Any]],
) -> list[_AgendaSlotItems]:
    """Group the items (sorted by start) into slots of items that
    overlap in time.
    """
    groups: list[_AgendaSlotItems] = []
    for item in items:
        if groups and item['starts_at'] < groups[-1].ends_at:
            group = groups[-1]
            group.items.append(item)
            group.ends_at = max(group.ends_at, item['ends_at'])
        else:
            groups.append(
                _AgendaSlotItems(
                    items=[item],
                    starts_at=item['starts_at'],
                    ends_at=item['ends_at'],
                )
            )
    return groups


def _build_agenda_slot(slot_items: _AgendaSlotItems) -> dict[str, Any]:
    starts_at = slot_items.starts_at
    ends_at = slot_items.ends_at
    items = slot_items.items
    duration_minutes = int((ends_at - starts_at).total_seconds() // 60)
    return {
        'starts_at': starts_at,
        'ends_at': ends_at,
        'start_label': format_datetime(starts_at, 'HH:mm'),
        'end_label': format_datetime(ends_at, 'HH:mm'),
        'time_label': (
            f'{format_datetime(starts_at, "HH:mm")} - '
            f'{format_datetime(ends_at, "HH:mm")}'
        ),
        'duration_minutes': duration_minutes,
        'duration_label': gettext('%(minutes)s min.', minutes=duration_minutes),
        'items': items,
        'item_count': len(items),
        'tournament_count': len({item['tournament'].id for item in items}),
        'is_parallel': len(items) > 1,
    }
