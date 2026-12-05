"""
byceps.services.tournament.participant_match_state
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Match states derived from the slots and the assigned participants.

A match is ready once no slot waits for a participant any more, at
least two participants sit in it, all of them may play, and the
tournament is running. A slot waits as long as it is empty and is fed
by a match that is not completed yet; an empty slot that will stay
empty (a free place of a free-for-all match) does not hold it up.

In a running tournament, a match into which a withdrawn participant
has moved goes to admin review, with the reason given, so that an
admin decides it (e.g. as a walkover).

The calculation never changes a match whose report waits for
confirmation, that waits for an admin, or that is completed: moving a
participant in later must not lose the reason it is held for.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import select

from byceps.database import db

from .dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from .match_advancement_byes import is_unresolved_source_slot
from .match_ready import announce_match_ready
from .models import (
    AuditObject,
    MatchID,
    MatchState,
    ParticipantID,
    ParticipantStatus,
    TournamentStatus,
)
from .service_helpers import append_audit_log


BRACKET_READY_PARTICIPANT_STATUS_VALUES = {
    ParticipantStatus.ready.value,
    ParticipantStatus.locked.value,
}

# States a recalculation leaves alone: a report waits for confirmation,
# the admins decide, or the match is over.
HELD_MATCH_STATES = frozenset(
    {
        MatchState.pending_confirmation,
        MatchState.needs_admin_review,
        MatchState.disputed,
        MatchState.completed,
    }
)

REVIEW_REASON_PARTICIPANT_DROPPED = 'participant_dropped'


def refresh_match_states_for_participant_readiness(
    db_tournament: DbTournament,
    participant_id: ParticipantID,
) -> None:
    affected_matches = db.session.scalars(
        select(DbTournamentMatch)
        .join(
            DbTournamentMatchSlot,
            DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
        )
        .filter(DbTournamentMatch.tournament_id == db_tournament.id)
        .filter(DbTournamentMatchSlot.participant_id == participant_id)
        .filter(
            DbTournamentMatch.state.in_(
                [MatchState.pending.value, MatchState.ready.value]
            )
        )
    ).all()
    if not affected_matches:
        return

    match_ids = [db_match.id for db_match in affected_matches]
    db_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter(DbTournamentMatchSlot.match_id.in_(match_ids))
        .order_by(
            DbTournamentMatchSlot.match_id.asc(),
            DbTournamentMatchSlot.slot_no.asc(),
        )
    ).all()
    slots_by_match_id = _group_slots_by_match_id(db_slots)

    participant_status_value_by_participant_id = (
        get_participant_status_value_by_participant_id_for_slots(db_slots)
    )
    for db_match in affected_matches:
        if update_match_state(
            db_match,
            tournament_status=db_tournament.status,
            db_match_slots=slots_by_match_id.get(db_match.id, []),
            participant_status_value_by_participant_id=participant_status_value_by_participant_id,
        ):
            announce_match_ready(db_match)


def _group_slots_by_match_id(
    db_slots: list[DbTournamentMatchSlot],
) -> dict[MatchID, list[DbTournamentMatchSlot]]:
    slots_by_match_id: dict[MatchID, list[DbTournamentMatchSlot]] = defaultdict(
        list
    )
    for db_slot in db_slots:
        slots_by_match_id[db_slot.match_id].append(db_slot)
    return slots_by_match_id


def update_match_state(
    db_match: DbTournamentMatch,
    *,
    tournament_status: str,
    db_match_slots: list[DbTournamentMatchSlot],
    participant_status_value_by_participant_id: dict[ParticipantID, str]
    | None = None,
) -> bool:
    """Recalculate the state of a match that is not held (see
    `HELD_MATCH_STATES`) and store it; return whether it became ready."""
    previous_state = MatchState(db_match.state)
    if previous_state in HELD_MATCH_STATES:
        return False

    next_state = calculate_match_state_for_slots(
        tournament_status=tournament_status,
        db_match_slots=db_match_slots,
        participant_status_value_by_participant_id=participant_status_value_by_participant_id,
    )
    if next_state == previous_state:
        return False

    store_calculated_match_state(db_match, next_state)
    return next_state == MatchState.ready


def store_calculated_match_state(
    db_match: DbTournamentMatch, state: MatchState
) -> None:
    """Store a calculated state; a match that goes to admin review gets
    the reason and an entry in the audit log."""
    now = datetime.utcnow()
    db_match.state = state.value
    db_match.updated_at = now
    if state != MatchState.needs_admin_review:
        return

    db_match.dispute_reason_code = REVIEW_REASON_PARTICIPANT_DROPPED
    db_match.dispute_comment = None
    append_audit_log(
        actor_user_id=None,
        subject=AuditObject(object_type='match', object_id=db_match.id),
        action='match_needs_admin_review',
        payload={'reason_code': REVIEW_REASON_PARTICIPANT_DROPPED},
        created_at=now,
    )


def calculate_match_state_for_slots(
    *,
    tournament_status: str,
    db_match_slots: list[DbTournamentMatchSlot],
    participant_status_value_by_participant_id: dict[ParticipantID, str]
    | None = None,
) -> MatchState:
    participant_ids = _get_assigned_participant_ids(db_match_slots)
    if participant_status_value_by_participant_id is None:
        participant_status_value_by_participant_id = (
            _get_participant_status_value_by_participant_id(participant_ids)
        )
    statuses = {
        participant_status_value_by_participant_id.get(participant_id)
        for participant_id in participant_ids
    }

    is_live = tournament_status == TournamentStatus.live.value
    if is_live and ParticipantStatus.dropped.value in statuses:
        return MatchState.needs_admin_review

    if is_live and _is_ready_to_play(participant_ids, statuses, db_match_slots):
        return MatchState.ready

    return MatchState.pending


def _is_ready_to_play(
    participant_ids: list[ParticipantID],
    statuses: set[str | None],
    db_match_slots: list[DbTournamentMatchSlot],
) -> bool:
    """Tell whether at least two ready participants are in the match
    and no slot still waits for one."""
    if len(participant_ids) < 2:
        return False
    if not statuses <= BRACKET_READY_PARTICIPANT_STATUS_VALUES:
        return False
    return not _waits_for_participant(db_match_slots)


def _waits_for_participant(db_match_slots: list[DbTournamentMatchSlot]) -> bool:
    """Tell whether an empty slot still gets a participant from a match
    that is not completed yet."""
    return any(is_unresolved_source_slot(slot) for slot in db_match_slots)


def _get_assigned_participant_ids(
    db_match_slots: list[DbTournamentMatchSlot],
) -> list[ParticipantID]:
    return [
        db_slot.participant_id
        for db_slot in db_match_slots
        if db_slot.participant_id is not None
    ]


def get_participant_status_value_by_participant_id_for_slots(
    db_match_slots: list[DbTournamentMatchSlot],
) -> dict[ParticipantID, str]:
    participant_ids = {
        db_slot.participant_id
        for db_slot in db_match_slots
        if db_slot.participant_id is not None
    }
    return _get_participant_status_value_by_participant_id(participant_ids)


def _get_participant_status_value_by_participant_id(
    participant_ids: Iterable[ParticipantID],
) -> dict[ParticipantID, str]:
    participant_ids = set(participant_ids)
    if not participant_ids:
        return {}

    rows = db.session.execute(
        select(
            DbTournamentParticipant.id,
            DbTournamentParticipant.status,
        ).filter(DbTournamentParticipant.id.in_(participant_ids))
    ).all()
    return {participant_id: status for participant_id, status in rows}
