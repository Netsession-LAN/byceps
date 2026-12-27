"""
byceps.services.tournament.waitlist.promotion
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who moves up from the waiting list: a pure function of the field, the
waiting list and the event.

-   Before the field is drawn, those waiting fill the free places, in
    the order they came in.
-   Once the check-in has ended – or the field is about to be drawn – a
    place counts as free if its participant has not checked in, and only
    those waiting who have checked in themselves move up.
-   When the field has been drawn, nobody moves up any more; whoever is
    still waiting leaves the list.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Sequence

from .models import (
    FieldState,
    WaitingParticipant,
    WaitlistChanges,
    WaitlistEvent,
)


_NO_CHANGES = WaitlistChanges(promoted=[], released=[])


def plan_changes(
    field: FieldState,
    waiting: Sequence[WaitingParticipant],
    event: WaitlistEvent,
) -> WaitlistChanges:
    """Return who moves up and who leaves the list (`waiting` in the
    order of the list)."""
    if event == WaitlistEvent.drawn:
        return WaitlistChanges(
            promoted=[],
            released=[entry.participant_id for entry in waiting],
        )

    if field.drawn:
        return _NO_CHANGES

    counts_checkins = _counts_checkins(field, event)
    candidates = _select_candidates(waiting, counts_checkins)
    free_places = _count_free_places(field, counts_checkins, len(candidates))
    return WaitlistChanges(
        promoted=[entry.participant_id for entry in candidates[:free_places]],
        released=[],
    )


def _counts_checkins(field: FieldState, event: WaitlistEvent) -> bool:
    """Return whether a place counts as taken only by a participant who
    has checked in."""
    return field.has_checkin and (
        field.checkin_closed or event == WaitlistEvent.field_closing
    )


def _select_candidates(
    waiting: Sequence[WaitingParticipant], counts_checkins: bool
) -> list[WaitingParticipant]:
    if not counts_checkins:
        return list(waiting)

    return [entry for entry in waiting if entry.checked_in]


def _count_free_places(
    field: FieldState, counts_checkins: bool, candidate_count: int
) -> int:
    if field.participant_limit is None:
        return candidate_count

    occupied = (
        field.checked_in_count if counts_checkins else field.participant_count
    )
    return max(0, field.participant_limit - occupied)
