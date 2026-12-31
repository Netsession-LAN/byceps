"""
byceps.services.tournament.waitlist.waitlist_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Switch the waiting list of a tournament on and off (and whether those
still waiting at the draw are told), put a participant on it, and let
those waiting move up on an admin's request.

The waiting list can be switched only while the tournament is a draft,
off only while nobody is waiting, and not for a tournament whose field
an extension manages (parts of the field, participants from tickets).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.field_membership import (
    is_field_managed_by_extension,
)
from byceps.services.tournament.models import (
    AuditObject,
    ParticipantID,
    Tournament,
    TournamentID,
    TournamentStatus,
)
from byceps.services.tournament.service_helpers import (
    append_audit_log,
    db_tournament_to_model,
)
from byceps.services.tournament.tournament_situation import (
    lock_tournament_for,
    TournamentAction,
)
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import waitlist_queries
from .dbmodels import DbTournamentWaitlist, DbTournamentWaitlistEntry
from .models import WaitlistChanges, WaitlistEvent
from .waitlist_changes import move_waitlist


def set_enabled(
    party_id: PartyID,
    tournament_id: TournamentID,
    enabled: bool,
    initiator: User,
    notify_released: bool = False,
) -> Result[None, str]:
    """Switch the waiting list of the tournament on or off.

    `notify_released`: tell those still waiting when the field is drawn
    that they have not got a place (only with the waiting list on).
    """
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.change_settings
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())
    tournament = db_tournament_to_model(lock_result.unwrap())

    refusal = _get_switch_refusal(tournament, enabled)
    if refusal is not None:
        db.session.rollback()
        return Err(refusal)

    if enabled != waitlist_queries.is_enabled(tournament_id):
        _switch(tournament_id, enabled, notify_released, initiator)
    elif enabled:
        _set_release_notice(tournament_id, notify_released, initiator)
    db.session.commit()
    return Ok(None)


def _get_switch_refusal(tournament: Tournament, enabled: bool) -> str | None:
    if tournament.status != TournamentStatus.draft:
        return gettext(
            'The waiting list can only be switched while the tournament is a draft.'
        )
    if enabled and is_field_managed_by_extension(tournament.id):
        return gettext(
            'A tournament with divisions or with participants from tickets '
            'has no waiting list.'
        )
    if not enabled and waitlist_queries.get_waiting_participant_ids(
        {tournament.id}
    ):
        return gettext(
            'The waiting list can only be switched off while nobody is waiting.'
        )
    return None


def _switch(
    tournament_id: TournamentID,
    enabled: bool,
    notify_released: bool,
    initiator: User,
) -> None:
    now = datetime.utcnow()
    if enabled:
        db.session.add(
            DbTournamentWaitlist(tournament_id, now, notify_released)
        )
        _log_switch(tournament_id, initiator, now, 'waitlist_enabled')
        if notify_released:
            _log_switch(
                tournament_id, initiator, now, 'waitlist_release_notice_enabled'
            )
    else:
        db.session.delete(db.session.get(DbTournamentWaitlist, tournament_id))
        _log_switch(tournament_id, initiator, now, 'waitlist_disabled')


def _set_release_notice(
    tournament_id: TournamentID, notify_released: bool, initiator: User
) -> None:
    db_waitlist = db.session.get(DbTournamentWaitlist, tournament_id)
    if db_waitlist.notify_released == notify_released:
        return

    db_waitlist.notify_released = notify_released
    action = (
        'waitlist_release_notice_enabled'
        if notify_released
        else 'waitlist_release_notice_disabled'
    )
    _log_switch(tournament_id, initiator, datetime.utcnow(), action)


def _log_switch(
    tournament_id: TournamentID,
    initiator: User,
    created_at: datetime,
    action: str,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action=action,
        payload={},
        created_at=created_at,
    )


def add_entry(tournament: Tournament, participant_id: ParticipantID) -> None:
    """Put the participant just registered on the waiting list."""
    db.session.add(
        DbTournamentWaitlistEntry(
            participant_id, tournament.id, datetime.utcnow()
        )
    )


def promote_by_admin(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[WaitlistChanges, str]:
    """Let those waiting fill the free places now."""
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        db.session.rollback()
        return Err(lock_result.unwrap_err())
    tournament = db_tournament_to_model(lock_result.unwrap())

    if waitlist_queries.is_field_drawn(tournament_id):
        db.session.rollback()
        return Err(
            gettext('Once the field is drawn, nobody moves up any more.')
        )

    changes = move_waitlist(tournament, WaitlistEvent.by_admin, initiator.id)
    db.session.commit()
    return Ok(changes)
