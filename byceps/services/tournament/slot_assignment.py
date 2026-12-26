"""
byceps.services.tournament.slot_assignment
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Admins put participants into match slots by hand.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentStage,
)
from .engines.registry import (
    find_stage_engine,
)
from .match_advancement import (
    auto_advance_byes,
)
from .match_ready import announce_match_ready
from .models import (
    MatchID,
    MatchState,
    ParticipantID,
    TournamentID,
    TournamentStatus,
)
from .participant_state import (
    calculate_match_state_for_slots,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_stage_to_model,
    db_tournament_to_model,
)
from .tournament_queries import ACTIVE_PARTICIPANT_STATUS_VALUES
from .tournament_situation import lock_tournament_of_party


@dataclass(frozen=True, kw_only=True)
class MatchSlotAssignment:
    """Which participant (or nobody) goes into which slot of a match."""

    match_id: MatchID
    slot_no: int
    participant_id: ParticipantID | None
    comment: str | None = None


def set_match_slot_participant_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    assignment: MatchSlotAssignment,
    initiator: User,
) -> Result[None, str]:
    # Slots are set in a draft only, which changes its structure: lock
    # the tournament first, like a publication or a removal does.
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    tournament = db_tournament_to_model(db_tournament)
    if tournament.status != TournamentStatus.draft:
        return Err(gettext('Matches can only be assigned in draft.'))

    match_id = assignment.match_id
    match_and_slot_result = _lock_manually_assignable_slot(
        tournament_id, match_id, assignment.slot_no
    )
    if match_and_slot_result.is_err():
        return Err(match_and_slot_result.unwrap_err())
    db_match, db_slot = match_and_slot_result.unwrap()

    participant_error = _check_optional_participant_assignable(
        tournament_id, db_match, assignment
    )
    if participant_error is not None:
        return Err(participant_error)

    db_slot.participant_id = assignment.participant_id

    previous_state = MatchState(db_match.state)
    next_state = _recalculate_match_state(
        db_tournament.status, db_match, match_id
    )

    _auto_advance_byes_of_match_stage(tournament_id, db_match)

    _announce_if_match_became_ready(db_match, previous_state, next_state)

    _append_slot_assignment_audit_log(initiator, assignment)

    db.session.commit()
    return Ok(None)


def _lock_manually_assignable_slot(
    tournament_id: TournamentID, match_id: MatchID, slot_no: int
) -> Result[tuple[DbTournamentMatch, DbTournamentMatchSlot], str]:
    """Lock match and slot; fail if the slot must not be set by hand."""
    db_match = db.session.scalar(
        select(DbTournamentMatch)
        .filter_by(id=match_id, tournament_id=tournament_id)
        .with_for_update()
    )
    if db_match is None:
        return Err(gettext('Unknown match.'))

    match_error = _check_match_accepts_slot_assignment(db_match, match_id)
    if match_error is not None:
        return Err(match_error)

    db_slot = db.session.scalar(
        select(DbTournamentMatchSlot)
        .filter_by(match_id=match_id, slot_no=slot_no)
        .with_for_update()
    )
    if db_slot is None:
        return Err(gettext('Unknown slot in match.'))

    # Slots that are fed by previous matches are maintained by bracket logic.
    if db_slot.source_match_slot_id is not None:
        return Err(
            gettext(
                'This slot depends on a previous match and cannot be changed '
                'manually.'
            )
        )

    return Ok((db_match, db_slot))


def _check_optional_participant_assignable(
    tournament_id: TournamentID,
    db_match: DbTournamentMatch,
    assignment: MatchSlotAssignment,
) -> str | None:
    participant_id = assignment.participant_id
    if participant_id is None:
        return None

    return _check_participant_assignable(
        tournament_id,
        db_match,
        assignment.match_id,
        assignment.slot_no,
        participant_id,
    )


def _announce_if_match_became_ready(
    db_match: DbTournamentMatch,
    previous_state: MatchState,
    next_state: MatchState,
) -> None:
    if previous_state != MatchState.ready and next_state == MatchState.ready:
        announce_match_ready(db_match)


def _append_slot_assignment_audit_log(
    initiator: User, assignment: MatchSlotAssignment
) -> None:
    participant_id = assignment.participant_id
    comment = assignment.comment
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='match', object_id=assignment.match_id),
        action='match_slot_assignment_updated_by_admin',
        payload={
            'slot_no': assignment.slot_no,
            'participant_id': (
                str(participant_id) if participant_id is not None else None
            ),
            'comment': comment.strip() if comment else None,
        },
        created_at=datetime.utcnow(),
    )


def _check_match_accepts_slot_assignment(
    db_match: DbTournamentMatch, match_id: MatchID
) -> str | None:
    """Return an error message if the match's slots must not be changed."""
    if db_match.state in {
        MatchState.completed.value,
        MatchState.pending_confirmation.value,
        MatchState.needs_admin_review.value,
        MatchState.disputed.value,
    }:
        return gettext(
            'Slots can only be assigned for pending or ready matches.'
        )

    db_result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=match_id)
    )
    if db_result is not None:
        return gettext('Once a result exists, slots can no longer be assigned.')

    return None


def _check_participant_assignable(
    tournament_id: TournamentID,
    db_match: DbTournamentMatch,
    match_id: MatchID,
    slot_no: int,
    participant_id: ParticipantID,
) -> str | None:
    """Return an error message if the participant must not be put into
    that slot of the match."""
    db_participant = db.session.scalar(
        select(DbTournamentParticipant)
        .filter_by(id=participant_id, tournament_id=tournament_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )
    if db_participant is None:
        return gettext('Unknown participant.')

    duplicate_in_match = db.session.scalar(
        select(DbTournamentMatchSlot.id)
        .filter_by(match_id=match_id, participant_id=participant_id)
        .filter(DbTournamentMatchSlot.slot_no != slot_no)
    )
    if duplicate_in_match is not None:
        return gettext('The participant is already assigned to this match.')

    duplicate_in_round = db.session.scalar(
        select(DbTournamentMatchSlot.id)
        .join(
            DbTournamentMatch,
            DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
        )
        .filter(DbTournamentMatch.stage_id == db_match.stage_id)
        .filter(DbTournamentMatch.round_no == db_match.round_no)
        .filter(DbTournamentMatchSlot.participant_id == participant_id)
        .filter(DbTournamentMatchSlot.match_id != match_id)
    )
    if duplicate_in_round is not None:
        return gettext('The participant is already assigned in this round.')

    return None


def _recalculate_match_state(
    tournament_status: str,
    db_match: DbTournamentMatch,
    match_id: MatchID,
) -> MatchState:
    """Recalculate and store the match's state from its slots."""
    db_match_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter_by(match_id=match_id)
        .order_by(DbTournamentMatchSlot.slot_no.asc())
    ).all()
    next_state = calculate_match_state_for_slots(
        tournament_status=tournament_status,
        db_match_slots=db_match_slots,
    )
    db_match.state = next_state.value
    db_match.updated_at = datetime.utcnow()
    return next_state


def _auto_advance_byes_of_match_stage(
    tournament_id: TournamentID, db_match: DbTournamentMatch
) -> None:
    db_stage = db.session.get(DbTournamentStage, db_match.stage_id)
    if db_stage is not None:
        stage = db_stage_to_model(db_stage)
        auto_advance_byes(
            tournament_id,
            stage,
            engine=find_stage_engine(stage.type),
        )
