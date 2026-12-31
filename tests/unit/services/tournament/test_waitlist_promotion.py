"""
Who moves up from the waiting list, for every event.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.waitlist.models import (
    FieldState,
    WaitingParticipant,
    WaitlistEvent,
)
from byceps.services.tournament.waitlist.promotion import plan_changes


def _field(**changes) -> FieldState:
    values = {
        'participant_limit': 4,
        'participant_count': 4,
        'checked_in_count': 0,
        'has_checkin': False,
        'checkin_closed': False,
        'drawn': False,
    }
    values.update(changes)
    return FieldState(**values)


def _waiting(*checked_in: bool) -> list[WaitingParticipant]:
    return [
        WaitingParticipant(participant_id=f'w{i}', checked_in=value)
        for i, value in enumerate(checked_in, start=1)
    ]


@pytest.mark.parametrize(
    ('participant_count', 'expected'),
    [
        (4, []),  # full
        (3, ['w1']),  # one place free: the oldest moves up
        (2, ['w1', 'w2']),
        (0, ['w1', 'w2', 'w3']),  # more places than waiting
        (5, []),  # over the limit (e.g. limit lowered)
    ],
)
def test_free_places_are_filled_in_order(participant_count, expected):
    changes = plan_changes(
        _field(participant_count=participant_count),
        _waiting(False, False, False),
        WaitlistEvent.place_freed,
    )

    assert changes.promoted == expected
    assert changes.released == []


def test_without_limit_everybody_moves_up():
    changes = plan_changes(
        _field(participant_limit=None),
        _waiting(False, False),
        WaitlistEvent.place_freed,
    )

    assert changes.promoted == ['w1', 'w2']


def test_an_admin_fills_the_free_places_like_a_freed_place():
    changes = plan_changes(
        _field(participant_count=3),
        _waiting(False, False),
        WaitlistEvent.by_admin,
    )

    assert changes.promoted == ['w1']


def test_nothing_without_anybody_waiting():
    changes = plan_changes(
        _field(participant_count=0), [], WaitlistEvent.field_closing
    )

    assert changes.promoted == []
    assert changes.released == []


@pytest.mark.parametrize(
    ('event', 'checkin_closed'),
    [
        (WaitlistEvent.field_closing, False),  # about to draw
        (WaitlistEvent.field_closing, True),  # check-in ended
        (WaitlistEvent.place_freed, True),  # left after the check-in
        (WaitlistEvent.by_admin, True),
    ],
)
def test_after_the_checkin_only_those_checked_in_count(event, checkin_closed):
    # 4 places, 4 in the field, but only 2 of them have checked in.
    field = _field(
        participant_count=4,
        checked_in_count=2,
        has_checkin=True,
        checkin_closed=checkin_closed,
    )

    changes = plan_changes(field, _waiting(False, True, True, True), event)

    assert changes.promoted == ['w2', 'w3']


def test_while_the_checkin_is_open_a_freed_place_goes_to_the_oldest():
    field = _field(
        participant_count=3,
        checked_in_count=1,
        has_checkin=True,
        checkin_closed=False,
    )

    changes = plan_changes(
        field, _waiting(False, True), WaitlistEvent.place_freed
    )

    assert changes.promoted == ['w1']


def test_with_checkin_nobody_checked_in_moves_up_at_closing():
    field = _field(participant_count=4, checked_in_count=1, has_checkin=True)

    changes = plan_changes(
        field, _waiting(False, False), WaitlistEvent.field_closing
    )

    assert changes.promoted == []


@pytest.mark.parametrize('event', list(WaitlistEvent))
def test_once_drawn_nobody_moves_up(event):
    changes = plan_changes(
        _field(participant_count=0, drawn=True), _waiting(True, True), event
    )

    assert changes.promoted == []


def test_when_drawn_everybody_still_waiting_leaves():
    changes = plan_changes(
        _field(drawn=True), _waiting(True, False), WaitlistEvent.drawn
    )

    assert changes.promoted == []
    assert changes.released == ['w1', 'w2']
