"""
byceps.services.tournament.checkin_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Optional check-in before a tournament starts. It is active only when the
tournament has a check-in window (`checkin_open_at` and `checkin_close_at`;
extensions can apply other windows to some stages or participants, see
`checkin_windows`).
Within the window, a solo player checks in themselves, a team is checked in
by its captain; admins check participants in by hand. Who may check in
when is decided in `checkin_rules`. Only checked-in participants get into
the bracket; the matches cannot be generated while the window is still
open.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .checkin_rules import get_checkin_refusal
from .checkin_windows import get_checkin_window
from .coin_participant_refunds import refund_coins_of_participants
from .dbmodels import DbTournamentParticipant
from .field_membership import filter_field
from .models import (
    CheckinState,
    Participant,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    StageID,
    Tournament,
    TournamentID,
)
from .locks import lock_participant
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_participant_to_model,
    db_tournament_to_model,
)
from .tournament_situation import lock_tournament_of_party


_CHECKIN_ALLOWED_STATUSES = {
    ParticipantStatus.ready.value,
    ParticipantStatus.locked.value,
}


class CheckinPhase(Enum):
    before = 'before'
    open = 'open'
    closed = 'closed'


def has_checkin(
    tournament: Tournament,
    *,
    stage_id: StageID | None = None,
    participant_id: ParticipantID | None = None,
) -> bool:
    return get_checkin_window(
        tournament, stage_id=stage_id, participant_id=participant_id
    ).is_active


def get_checkin_phase(
    tournament: Tournament,
    now: datetime | None = None,
    *,
    stage_id: StageID | None = None,
    participant_id: ParticipantID | None = None,
) -> CheckinPhase | None:
    """Return the phase of the check-in window, or None without one."""
    window = get_checkin_window(
        tournament, stage_id=stage_id, participant_id=participant_id
    )
    if window.open_at is None or window.close_at is None:
        return None
    now = now or datetime.utcnow()
    if now < window.open_at:
        return CheckinPhase.before
    if now <= window.close_at:
        return CheckinPhase.open
    return CheckinPhase.closed


def select_checked_in_participants(
    tournament: Tournament,
    participants: list[Participant],
    *,
    stage_id: StageID | None = None,
) -> list[Participant]:
    """Without a check-in window everybody counts, otherwise only the
    checked-in participants."""
    return [
        p
        for p in participants
        if p.checkin_state == CheckinState.checked_in
        or not has_checkin(tournament, stage_id=stage_id, participant_id=p.id)
    ]


def check_generation_allowed(
    tournament: Tournament, stage_id: StageID | None = None
) -> str | None:
    """Return why the bracket cannot be generated yet, or None."""
    phase = get_checkin_phase(tournament, stage_id=stage_id)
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
        filter_field(
            select(DbTournamentParticipant.checkin_state).where(
                DbTournamentParticipant.tournament_id == tournament.id,
                DbTournamentParticipant.status.in_(_CHECKIN_ALLOWED_STATUSES),
            ),
            {tournament.id},
        )
    ).all()
    return states.count(CheckinState.checked_in.value), len(states)


def mark_missed_checkins(tournament: Tournament) -> None:
    """After their window, whoever did not check in has missed it and
    gets the coins back if the refund policy says so (they have not
    played). Within the caller's transaction."""
    db_pending = db.session.scalars(
        select(DbTournamentParticipant).filter_by(
            tournament_id=tournament.id,
            checkin_state=CheckinState.pending.value,
        )
    ).all()
    now = datetime.utcnow()
    db_missing = [
        db_participant
        for db_participant in db_pending
        if get_checkin_phase(tournament, now, participant_id=db_participant.id)
        == CheckinPhase.closed
    ]
    for db_participant in db_missing:
        db_participant.checkin_state = CheckinState.missed.value
    refund_coins_of_participants(tournament, db_missing, None)


def check_in(
    party_id: PartyID, tournament_id: TournamentID, user: User
) -> Result[Participant, str]:
    """Check the user's solo entry, or the team they are captain of, in.

    Locks the tournament shared, then the participant: a second check-in
    at the same time (by the player or an admin) waits and then changes
    nothing.
    """
    db_tournament = lock_tournament_of_party(
        party_id, tournament_id, shared=True
    )
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))
    tournament = db_tournament_to_model(db_tournament)

    participant_id = _find_participant_id_to_check_in(tournament_id, user)
    db_participant = (
        lock_participant(participant_id) if participant_id is not None else None
    )

    refusal = get_checkin_refusal(tournament, db_participant, by_admin=False)
    if refusal is not None:
        db.session.rollback()
        return Err(refusal)

    _set_checkin_state(
        db_participant, CheckinState.checked_in, user, 'participant_checked_in'
    )
    return Ok(db_participant_to_model(db_participant))


def _find_participant_id_to_check_in(
    tournament_id: TournamentID, user: User
) -> ParticipantID | None:
    """The user's solo entry, or the team they are captain of; an
    active one before one that has left."""
    rows = db.session.execute(
        select(DbTournamentParticipant.id, DbTournamentParticipant.status)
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
    ).all()
    rows.sort(key=lambda row: row.status == ParticipantStatus.dropped.value)
    return rows[0].id if rows else None


def set_checkin_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id,
    checked_in: bool,
    initiator: User,
) -> Result[Participant, str]:
    """Check a participant in (or take it back) on their behalf, e.g. when
    a player has trouble at their seat. While the tournament is running,
    this works outside the window, too (see `checkin_rules`)."""
    db_tournament = lock_tournament_of_party(
        party_id, tournament_id, shared=True
    )
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))
    tournament = db_tournament_to_model(db_tournament)

    db_participant = lock_participant(participant_id)
    if db_participant is not None and db_participant.tournament_id != (
        tournament_id
    ):
        db_participant = None

    refusal = get_checkin_refusal(tournament, db_participant, by_admin=True)
    if refusal is not None:
        db.session.rollback()
        return Err(refusal)

    new_state = CheckinState.checked_in if checked_in else CheckinState.pending
    action = (
        'participant_checked_in_by_admin'
        if checked_in
        else 'participant_checkin_revoked_by_admin'
    )
    _set_checkin_state(db_participant, new_state, initiator, action)
    return Ok(db_participant_to_model(db_participant))


def _set_checkin_state(
    db_participant: DbTournamentParticipant,
    new_state: CheckinState,
    actor: User,
    action: str,
) -> None:
    """Change the check-in state and log it; repeating changes nothing."""
    if db_participant.checkin_state != new_state.value:
        db_participant.checkin_state = new_state.value
        append_audit_log(
            actor_user_id=actor.id,
            subject=AuditObject(
                object_type='participant', object_id=db_participant.id
            ),
            action=action,
            payload={},
            created_at=datetime.utcnow(),
        )
    db.session.commit()
