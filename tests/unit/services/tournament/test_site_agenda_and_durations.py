"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace

import pytest

from byceps.services.tournament.blueprints.site.presentation_helpers import (
    get_stage_duration_minutes,
)
from byceps.services.tournament.blueprints.site.timetable_agenda_days import (
    _group_overlapping_items,
)


def _item(start_hour: int, end_hour: int) -> dict:
    return {
        'starts_at': datetime(2026, 12, 6, start_hour),
        'ends_at': datetime(2026, 12, 6, end_hour),
    }


def test_overlapping_agenda_items_share_a_slot():
    first, second, third = _item(10, 12), _item(11, 13), _item(13, 14)

    groups = _group_overlapping_items([first, second, third])

    assert [group.items for group in groups] == [[first, second], [third]]
    assert groups[0].starts_at == datetime(2026, 12, 6, 10)
    assert groups[0].ends_at == datetime(2026, 12, 6, 13)
    assert groups[1].ends_at == datetime(2026, 12, 6, 14)


def test_contained_agenda_item_keeps_slot_end():
    groups = _group_overlapping_items([_item(10, 14), _item(11, 12)])

    assert len(groups) == 1
    assert groups[0].ends_at == datetime(2026, 12, 6, 14)


def test_no_agenda_items_give_no_slots():
    assert _group_overlapping_items([]) == []


@pytest.mark.parametrize(
    ('raw_duration', 'expected'),
    [
        (45, 45),
        ('30', 30),
        (0, None),
        ('0', None),
        (-5, None),
        ('abc', None),
        (None, None),
    ],
)
def test_stage_duration_minutes(raw_duration, expected):
    stage = SimpleNamespace(settings={'match_duration_minutes': raw_duration})

    assert get_stage_duration_minutes(stage) == expected
