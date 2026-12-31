"""
The days of the party timetable follow the time zone of the
installation (Europe/Berlin in the tests), and rounds outside of the
days of the party are shown, too.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import date, datetime
from types import SimpleNamespace
from uuid import uuid4

from freezegun import freeze_time
import pytest

from byceps.services.tournament.blueprints.site import (
    timetable_helpers,
    timetable_tournament_agenda,
)


PARTY = SimpleNamespace(
    id='party-1',
    starts_at=datetime(2026, 12, 5, 10, 0),  # UTC
    ends_at=datetime(2026, 12, 8, 18, 0),
)


@pytest.fixture
def rounds_at(admin_app, monkeypatch):
    """Let the timetable see one tournament whose rounds start at the
    given (UTC) times."""

    def _rounds_at(*starts):
        tournament = SimpleNamespace(
            id=uuid4(), title='Cup', starts_at=starts[0]
        )
        stage = SimpleNamespace(
            id=uuid4(),
            order_no=1,
            name='KO',
            settings={'match_duration_minutes': 30},
        )
        matches = [
            SimpleNamespace(stage_id=stage.id, round_no=no, scheduled_at=start)
            for no, start in enumerate(starts, start=1)
        ]
        monkeypatch.setattr(
            timetable_helpers,
            'get_tournaments_for_party',
            lambda party_id, **kwargs: [tournament],
        )
        monkeypatch.setattr(
            timetable_tournament_agenda,
            'get_stages_for_tournament',
            lambda party_id, tournament_id: [stage],
        )
        monkeypatch.setattr(
            timetable_tournament_agenda,
            'get_matches_for_tournament',
            lambda party_id, tournament_id: matches,
        )

    return _rounds_at


def _days_with_rounds(timetable) -> dict[date, int]:
    return {
        day['date']: day['item_count']
        for day in timetable['agenda_days']
        if day['items']
    }


def test_a_round_after_local_midnight_belongs_to_the_new_day(rounds_at):
    """23:30 UTC on 6 December is 00:30 on 7 December in Berlin."""
    rounds_at(datetime(2026, 12, 6, 23, 30))

    with freeze_time('2026-12-01 12:00'):
        timetable = timetable_helpers.build_party_timetable(PARTY)

    assert _days_with_rounds(timetable) == {date(2026, 12, 7): 1}


@pytest.mark.parametrize(
    ('now_utc', 'expected_today'),
    [
        ('2026-12-06 22:59', date(2026, 12, 6)),  # 23:59 in Berlin
        ('2026-12-06 23:00', date(2026, 12, 7)),  # 00:00 in Berlin
    ],
)
def test_today_changes_at_local_midnight(rounds_at, now_utc, expected_today):
    rounds_at(datetime(2026, 12, 6, 12, 0))

    with freeze_time(now_utc):
        timetable = timetable_helpers.build_party_timetable(PARTY)

    assert timetable['selected_day'] == expected_today
    today_flags = [
        day['date'] for day in timetable['agenda_days'] if day['is_today']
    ]
    assert today_flags == [expected_today]


def test_summer_time_shifts_the_day_boundary_by_two_hours(rounds_at):
    """In summer, Berlin is two hours ahead of UTC."""
    summer_party = SimpleNamespace(
        id='party-2',
        starts_at=datetime(2026, 7, 3, 10, 0),
        ends_at=datetime(2026, 7, 5, 18, 0),
    )
    rounds_at(datetime(2026, 7, 3, 22, 30), datetime(2026, 7, 3, 21, 30))

    with freeze_time('2026-06-01 12:00'):
        timetable = timetable_helpers.build_party_timetable(summer_party)

    assert _days_with_rounds(timetable) == {
        date(2026, 7, 3): 1,
        date(2026, 7, 4): 1,
    }


def test_rounds_outside_the_party_days_are_shown(rounds_at):
    """A round two weeks after the party got lost."""
    rounds_at(datetime(2026, 12, 20, 15, 0))

    with freeze_time('2026-12-01 12:00'):
        timetable = timetable_helpers.build_party_timetable(PARTY)

    assert date(2026, 12, 20) in {
        day['date'] for day in timetable['available_days']
    }
    assert _days_with_rounds(timetable) == {date(2026, 12, 20): 1}
