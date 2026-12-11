"""
byceps.services.tournament.checkin_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Optional check-in before a tournament starts. It is active only when the
tournament has a check-in window (`checkin_open_at` and `checkin_close_at`).
Within the window, a solo player checks in themselves, a team is checked in
by its captain. Only checked-in participants get into the bracket; the
matches cannot be generated while the window is still open.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from flask_babel import gettext
from sqlalchemy import select, update

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentParticipant
from .models import (
    CheckinState,
    Participant,
    ParticipantStatus,
    ParticipantType,
    Tournament,
    TournamentID,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_participant_to_model,
    db_tournament_to_model,
)
from .tournament_queries import find_db_tournament_for_party


_CHECKIN_ALLOWED_STATUSES = {
    ParticipantStatus.ready.value,
    ParticipantStatus.checked_in.value,
    ParticipantStatus.locked.value,
}


class CheckinPhase(Enum):
    before = 'before'
    open = 'open'
    closed = 'closed'


def has_checkin(tournament: Tournament) -> bool:
    return (
        tournament.checkin_open_at is not None
        and tournament.checkin_close_at is not None
    )


def get_checkin_phase(
    tournament: Tournament, now: datetime | None = None
) -> CheckinPhase | None:
    """Return the phase of the check-in window, or None without one."""
    if not has_checkin(tournament):
        return None
    now = now or datetime.utcnow()
    if now < tournament.checkin_open_at:
        return CheckinPhase.before
    if now <= tournament.checkin_close_at:
        return CheckinPhase.open
    return CheckinPhase.closed


def select_checked_in_participants(
    tournament: Tournament, participants: list[Participant]
) -> list[Participant]:
    """Without a check-in window everybody counts, otherwise only the
    checked-in participants."""
    if not has_checkin(tournament):
        return participants
    return [
        p for p in participants if p.checkin_state == CheckinState.checked_in
    ]


def check_generation_allowed(tournament: Tournament) -> str | None:
    """Return why the bracket cannot be generated yet, or None."""
    phase = get_checkin_phase(tournament)
    if phase == CheckinPhase.before:
        return gettext(
            'The check-in has not started yet. Matches can only be generated '
            'after the check-in has ended.'
        )
    if phase == CheckinPhase.open:
        return gettext(
            'The check-in is still running. Matches can only be generated '
            'after the check-in has ended.'
        )
    return None


def count_checkins(tournament: Tournament) -> tuple[int, int] | None:
    """Return (checked in, all active participants), or None without a
    check-in window."""
    if not has_checkin(tournament):
        return None
    states = db.session.scalars(
        select(DbTournamentParticipant.checkin_state).where(
            DbTournamentParticipant.tournament_id == tournament.id,
            DbTournamentParticipant.status.in_(_CHECKIN_ALLOWED_STATUSES),
        )
    ).all()
    return states.count(CheckinState.checked_in.value), len(states)


def mark_missed_checkins(tournament: Tournament) -> None:
    """After the window, whoever did not check in has missed it. Within
    the caller's transaction."""
    if get_checkin_phase(tournament) != CheckinPhase.closed:
        return
    db.session.execute(
        update(DbTournamentParticipant)
        .where(
            DbTournamentParticipant.tournament_id == tournament.id,
            DbTournamentParticipant.checkin_state == CheckinState.pending.value,
        )
        .values(checkin_state=CheckinState.missed.value)
    )


def check_in(
    party_id: PartyID, tournament_id: TournamentID, user: User
) -> Result[Participant, str]:
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))
    tournament = db_tournament_to_model(db_tournament)

    phase_error = _get_checkin_phase_error(tournament)
    if phase_error is not None:
        return Err(phase_error)

    db_participant = _find_db_participant_to_check_in(tournament_id, user)
    if db_participant is None:
        return Err(
            gettext(
                'You are not registered, or only the team captain can check in the '
                'team.'
            )
        )
    if db_participant.status not in _CHECKIN_ALLOWED_STATUSES:
        return Err(gettext('The team is not ready yet and cannot check in.'))

    if db_participant.checkin_state != CheckinState.checked_in.value:
        db_participant.checkin_state = CheckinState.checked_in.value
        append_audit_log(
            actor_user_id=user.id,
            subject=AuditObject(
                object_type='participant', object_id=db_participant.id
            ),
            action='participant_checked_in',
            payload={},
            created_at=datetime.utcnow(),
        )
        db.session.commit()

    return Ok(db_participant_to_model(db_participant))


def _get_checkin_phase_error(tournament: Tournament) -> str | None:
    phase = get_checkin_phase(tournament)
    if phase is None:
        return gettext('This tournament has no check-in.')
    if phase != CheckinPhase.open:
        return gettext('The check-in is not open right now.')
    return None


def _find_db_participant_to_check_in(
    tournament_id: TournamentID, user: User
) -> DbTournamentParticipant | None:
    """The user's solo entry, or the team they are captain of."""
    return db.session.scalars(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id)
        .filter(
            (
                (DbTournamentParticipant.type == ParticipantType.user.value)
                & (DbTournamentParticipant.user_id == user.id)
            )
            | (
                (DbTournamentParticipant.type == ParticipantType.team.value)
                & (DbTournamentParticipant.manager_user_id == user.id)
            )
        )
    ).first()


def set_checkin_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id,
    checked_in: bool,
    initiator: User,
) -> Result[Participant, str]:
    """Check a participant in (or take it back) on their behalf, e.g. when
    a player has trouble at their seat. Works outside the window, too."""
    if find_db_tournament_for_party(party_id, tournament_id) is None:
        return Err(gettext('Unknown tournament.'))

    db_participant = db.session.get(DbTournamentParticipant, participant_id)
    if db_participant is None or db_participant.tournament_id != tournament_id:
        return Err(gettext('Unknown participant.'))

    new_state = CheckinState.checked_in if checked_in else CheckinState.pending
    if db_participant.checkin_state != new_state.value:
        db_participant.checkin_state = new_state.value
        append_audit_log(
            actor_user_id=initiator.id,
            subject=AuditObject(
                object_type='participant', object_id=db_participant.id
            ),
            action=(
                'participant_checked_in_by_admin'
                if checked_in
                else 'participant_checkin_revoked_by_admin'
            ),
            payload={},
            created_at=datetime.utcnow(),
        )
        db.session.commit()

    return Ok(db_participant_to_model(db_participant))
