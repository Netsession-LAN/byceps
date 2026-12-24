"""
The reconciliation of a field with the tickets, as a pure function:
every case of the tickets and the field, and reconciling the outcome
again changes nothing.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest

from byceps.services.tournament.ticket_entries.reconciliation import (
    reconcile,
)
from byceps.services.tournament.ticket_entries.reconciliation_models import (
    FieldState,
    LossReason,
    SourceTicket,
    TicketEntry,
    TicketState,
)


START = datetime(2026, 12, 1, 12, 0)
DAY_1 = UUID('00000000-0000-0000-0000-0000000000d1')
DAY_2 = UUID('00000000-0000-0000-0000-0000000000d2')
WHOLE_FIELD = None


def _ticket(user_id=None, *, minutes=0, division_id=None, ticket_id=None):
    return SourceTicket(
        id=ticket_id or uuid4(),
        created_at=START + timedelta(minutes=minutes),
        user_id=user_id,
        division_id=division_id,
    )


def _entry(ticket, *, user_id=None, active=True, drawn=False):
    return TicketEntry(
        participant_id=uuid4(),
        ticket_id=ticket.id if ticket is not None else None,
        user_id=user_id if user_id is not None else ticket.user_id,
        division_id=ticket.division_id if ticket is not None else None,
        is_active=active,
        is_drawn=drawn,
    )


def _field(*, open_targets=(WHOLE_FIELD, DAY_1, DAY_2), free=None, others=()):
    return FieldState(
        open_targets=frozenset(open_targets),
        free_places=dict(free or {}),
        other_user_ids=frozenset(others),
    )


def _states(result) -> dict:
    return {status.ticket_id: status.state for status in result.ticket_statuses}


# entering


def test_a_ticket_with_a_user_enters_the_user():
    user_id = uuid4()
    ticket = _ticket(user_id, division_id=DAY_1)

    result = reconcile([ticket], [], _field())

    assert [
        (a.ticket_id, a.user_id, a.division_id) for a in result.additions
    ] == [(ticket.id, user_id, DAY_1)]
    assert _states(result) == {ticket.id: TicketState.to_be_entered}


def test_a_ticket_without_a_user_enters_nobody():
    ticket = _ticket()

    result = reconcile([ticket], [], _field())

    assert result.change_count == 0
    assert _states(result) == {ticket.id: TicketState.without_user}


def test_the_older_of_two_tickets_of_a_user_counts():
    user_id = uuid4()
    newer = _ticket(user_id, minutes=5, division_id=DAY_2)
    older = _ticket(user_id, minutes=1, division_id=DAY_1)

    result = reconcile([newer, older], [], _field())

    assert [a.ticket_id for a in result.additions] == [older.id]
    assert _states(result) == {
        older.id: TicketState.to_be_entered,
        newer.id: TicketState.second_ticket,
    }


def test_the_second_ticket_of_an_entered_user_enters_nobody():
    user_id = uuid4()
    first = _ticket(user_id, minutes=9)
    entry = _entry(first)
    second = _ticket(user_id, minutes=1)

    result = reconcile([first, second], [entry], _field())

    assert result.change_count == 0
    assert _states(result) == {
        first.id: TicketState.entered,
        second.id: TicketState.second_ticket,
    }


def test_a_user_who_takes_part_otherwise_is_not_entered_again():
    user_id = uuid4()
    ticket = _ticket(user_id)

    result = reconcile([ticket], [], _field(others=[user_id]))

    assert result.change_count == 0
    assert _states(result) == {ticket.id: TicketState.registered_otherwise}


def test_nobody_is_entered_into_a_drawn_division():
    ticket = _ticket(uuid4(), division_id=DAY_1)

    result = reconcile([ticket], [], _field(open_targets=[DAY_2]))

    assert result.change_count == 0
    assert _states(result) == {ticket.id: TicketState.field_drawn}


@pytest.mark.parametrize(
    ('free', 'expected_count'),
    [
        ({WHOLE_FIELD: 2}, 2),
        ({DAY_1: 1}, 1),
        ({WHOLE_FIELD: 5, DAY_1: 0}, 0),
        ({WHOLE_FIELD: 0, DAY_1: 5}, 0),
        ({}, 3),
    ],
)
def test_the_oldest_tickets_take_the_free_places(free, expected_count):
    tickets = [
        _ticket(uuid4(), minutes=minutes, division_id=DAY_1)
        for minutes in (3, 1, 2)
    ]

    result = reconcile(tickets, [], _field(free=free))

    by_age = sorted(tickets, key=lambda ticket: ticket.created_at)
    assert [a.ticket_id for a in result.additions] == [
        ticket.id for ticket in by_age[:expected_count]
    ]
    full = [t.id for t in by_age[expected_count:]]
    assert all(_states(result)[i] == TicketState.field_full for i in full)


def test_tickets_of_the_same_time_are_taken_in_the_order_of_their_id():
    first = _ticket(uuid4(), ticket_id=UUID(int=1))
    second = _ticket(uuid4(), ticket_id=UUID(int=2))

    result = reconcile([second, first], [], _field(free={WHOLE_FIELD: 1}))

    assert [a.ticket_id for a in result.additions] == [first.id]


# withdrawing


def test_a_revoked_ticket_withdraws_the_participant():
    entry = _entry(None, user_id=uuid4())

    result = reconcile([], [entry], _field())

    assert [(w.participant_id, w.reason) for w in result.withdrawals] == [
        (entry.participant_id, LossReason.ticket_revoked)
    ]
    assert result.hints == []


def test_a_passed_on_ticket_withdraws_the_old_user_and_enters_the_new():
    old_user_id, new_user_id = uuid4(), uuid4()
    ticket = _ticket(new_user_id, division_id=DAY_1)
    entry = _entry(ticket, user_id=old_user_id)

    result = reconcile([ticket], [entry], _field())

    assert [(w.participant_id, w.reason) for w in result.withdrawals] == [
        (entry.participant_id, LossReason.ticket_passed_on)
    ]
    assert [(a.ticket_id, a.user_id) for a in result.additions] == [
        (ticket.id, new_user_id)
    ]


def test_a_withdrawal_frees_its_place_for_the_next_ticket():
    old_user_id = uuid4()
    ticket = _ticket(uuid4(), division_id=DAY_1)
    entry = _entry(ticket, user_id=old_user_id)

    result = reconcile(
        [ticket], [entry], _field(free={WHOLE_FIELD: 0, DAY_1: 0})
    )

    assert len(result.withdrawals) == 1
    assert [a.ticket_id for a in result.additions] == [ticket.id]


def test_a_participant_with_another_ticket_moves_to_it():
    user_id = uuid4()
    other = _ticket(user_id, minutes=5)
    entry = _entry(None, user_id=user_id)

    result = reconcile([other], [entry], _field())

    assert [(t.participant_id, t.ticket_id) for t in result.transfers] == [
        (entry.participant_id, other.id)
    ]
    assert result.withdrawals == []
    assert result.additions == []
    assert _states(result) == {other.id: TicketState.entered}


def test_nobody_moves_to_a_ticket_another_entry_holds():
    user_id = uuid4()
    held = _ticket(user_id)
    holder = _entry(held, user_id=uuid4(), drawn=True)
    entry = _entry(None, user_id=user_id)

    result = reconcile([held], [holder, entry], _field())

    assert result.transfers == []
    assert [w.participant_id for w in result.withdrawals] == [
        entry.participant_id
    ]


# after the draw


@pytest.mark.parametrize(
    ('ticket_still_valid', 'reason'),
    [
        (False, LossReason.ticket_revoked),
        (True, LossReason.ticket_passed_on),
    ],
)
def test_after_the_draw_only_a_hint_is_given(ticket_still_valid, reason):
    old_user_id = uuid4()
    ticket = _ticket(uuid4())
    entry = _entry(ticket, user_id=old_user_id, drawn=True)

    tickets = [ticket] if ticket_still_valid else []
    result = reconcile(tickets, [entry], _field())

    assert result.change_count == 0
    assert [(h.participant_id, h.user_id, h.reason) for h in result.hints] == [
        (entry.participant_id, old_user_id, reason)
    ]
    if ticket_still_valid:
        assert _states(result) == {ticket.id: TicketState.field_drawn}


def test_a_drawn_participant_with_another_ticket_moves_to_it():
    user_id = uuid4()
    entry = _entry(None, user_id=user_id, drawn=True)
    other = _ticket(user_id)

    result = reconcile([other], [entry], _field(open_targets=[]))

    assert len(result.transfers) == 1
    assert result.hints == []


def test_in_a_closed_field_nothing_changes():
    entered = _ticket(uuid4())
    entry = _entry(entered, drawn=True)
    new = _ticket(uuid4())

    result = reconcile([entered, new], [entry], _field(open_targets=[]))

    assert result.change_count == 0
    assert _states(result) == {
        entered.id: TicketState.entered,
        new.id: TicketState.field_drawn,
    }


# participants withdrawn by an admin


def test_a_withdrawn_participant_is_not_entered_again():
    ticket = _ticket(uuid4())
    entry = _entry(ticket, active=False)

    result = reconcile([ticket], [entry], _field())

    assert result.change_count == 0
    assert _states(result) == {ticket.id: TicketState.withdrawn}


def test_a_withdrawn_participant_lets_go_of_a_ticket_passed_on():
    ticket = _ticket(uuid4())
    entry = _entry(ticket, user_id=uuid4(), active=False)

    result = reconcile([ticket], [entry], _field())

    assert result.releases == [entry.participant_id]
    assert [a.ticket_id for a in result.additions] == [ticket.id]


def test_a_withdrawn_participant_without_ticket_is_left_alone():
    entry = _entry(None, user_id=uuid4(), active=False)

    result = reconcile([], [entry], _field())

    assert result.change_count == 0


# reconciling again


def _scenarios():
    user_a, user_b, user_c = uuid4(), uuid4(), uuid4()
    passed_on = _ticket(user_b, minutes=1, division_id=DAY_1)
    second = _ticket(user_c, minutes=2, division_id=DAY_2)
    older = _ticket(user_c, minutes=0, division_id=DAY_1)
    lone = _ticket(user_a, minutes=3)
    return {
        'new tickets': ([older, second, lone, _ticket()], [], {}),
        'passed on': ([passed_on], [_entry(passed_on, user_id=user_a)], {}),
        'revoked': ([], [_entry(None, user_id=user_a)], {}),
        'full': ([older, passed_on, lone], [], {WHOLE_FIELD: 2}),
        'moved': ([second], [_entry(None, user_id=user_c)], {}),
        'drawn': (
            [passed_on],
            [_entry(passed_on, user_id=user_a, drawn=True)],
            {},
        ),
        'released': (
            [passed_on],
            [_entry(passed_on, user_id=user_a, active=False)],
            {DAY_1: 1},
        ),
    }


@pytest.mark.parametrize('name', list(_scenarios()))
def test_reconciling_the_outcome_again_changes_nothing(name):
    tickets, entries, free = _scenarios()[name]
    field = _field(free=free)
    first = reconcile(tickets, entries, field)

    entries, field = _apply(first, entries, field)
    second = reconcile(tickets, entries, field)

    assert second.change_count == 0
    assert second.hints == first.hints
    assert {s.state for s in second.ticket_statuses} <= {
        TicketState.entered,
        TicketState.without_user,
        TicketState.second_ticket,
        TicketState.field_full,
        TicketState.field_drawn,
        TicketState.withdrawn,
    }


def _apply(result, entries, field):
    """Apply the changes as the service does."""
    withdrawn = {w.participant_id for w in result.withdrawals}
    released = set(result.releases) | withdrawn
    moved = {t.participant_id: t.ticket_id for t in result.transfers}
    updated = []
    for entry in entries:
        updated.append(_apply_to_entry(entry, withdrawn, released, moved))
    for addition in result.additions:
        updated.append(
            TicketEntry(
                participant_id=uuid4(),
                ticket_id=addition.ticket_id,
                user_id=addition.user_id,
                division_id=addition.division_id,
                is_active=True,
                is_drawn=False,
            )
        )
    free = dict(field.free_places)
    for key in free:
        free[key] += len(result.withdrawals) - len(result.additions)
    return updated, replace(field, free_places=free)


def _apply_to_entry(entry, withdrawn, released, moved):
    participant_id = entry.participant_id
    if participant_id in released:
        return replace(
            entry,
            ticket_id=None,
            is_active=entry.is_active and participant_id not in withdrawn,
        )
    if participant_id in moved:
        return replace(entry, ticket_id=moved[participant_id])
    return entry
