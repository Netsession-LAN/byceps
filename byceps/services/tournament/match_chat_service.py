"""
byceps.services.tournament.match_chat_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Chat of the participants of a match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flask_babel import gettext
from sqlalchemy import or_, select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchChatMessage,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from .models import (
    MatchChatMessage,
    MatchID,
    ParticipantID,
    TournamentID,
    TournamentStatus,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_match_chat_message_to_model,
)
from .signals import match_chat_message_posted
from .tournament_situation import (
    check_action,
    lock_tournament_of_party,
    TournamentAction,
)
from .tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
    find_db_tournament_for_party,
)


@dataclass(frozen=True, kw_only=True)
class MatchChatRef:
    """Identifies the chat of a match of a tournament of a party."""

    party_id: PartyID
    tournament_id: TournamentID
    match_id: MatchID


def can_user_access_match_chat(
    chat: MatchChatRef,
    user_id: UserID,
    *,
    is_admin_or_referee: bool = False,
) -> bool:
    if is_admin_or_referee:
        return True

    if find_db_tournament_for_party(chat.party_id, chat.tournament_id) is None:
        return False

    if not _match_exists(chat.tournament_id, chat.match_id):
        return False

    match_participant_ids = _find_match_participant_ids(chat.match_id)
    if not match_participant_ids:
        return False

    user_participant_ids = _find_own_participant_ids(
        chat.tournament_id, user_id
    ) | _find_team_participant_ids(chat.tournament_id, user_id)

    return bool(user_participant_ids & match_participant_ids)


def _match_exists(tournament_id: TournamentID, match_id: MatchID) -> bool:
    match_count = db.session.scalar(
        select(db.func.count(DbTournamentMatch.id)).filter_by(
            id=match_id,
            tournament_id=tournament_id,
        )
    )
    return bool(match_count)


def _find_match_participant_ids(match_id: MatchID) -> set[ParticipantID]:
    return {
        participant_id
        for participant_id in db.session.scalars(
            select(DbTournamentMatchSlot.participant_id).filter_by(
                match_id=match_id
            )
        ).all()
        if participant_id is not None
    }


def _find_own_participant_ids(
    tournament_id: TournamentID, user_id: UserID
) -> set[ParticipantID]:
    """Participants the user is, or manages."""
    return set(
        db.session.scalars(
            select(DbTournamentParticipant.id)
            .filter_by(tournament_id=tournament_id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            )
            .filter(
                or_(
                    DbTournamentParticipant.user_id == user_id,
                    DbTournamentParticipant.manager_user_id == user_id,
                )
            )
        ).all()
    )


def _find_team_participant_ids(
    tournament_id: TournamentID, user_id: UserID
) -> set[ParticipantID]:
    """Team participants the user is a member of."""
    return set(
        db.session.scalars(
            select(DbTournamentTeamMember.participant_id)
            .join(
                DbTournamentParticipant,
                DbTournamentParticipant.id
                == DbTournamentTeamMember.participant_id,
            )
            .filter(DbTournamentParticipant.tournament_id == tournament_id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            )
            .filter(DbTournamentTeamMember.user_id == user_id)
        ).all()
    )


def get_match_chat_messages(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
) -> list[MatchChatMessage]:
    if find_db_tournament_for_party(party_id, tournament_id) is None:
        return []

    db_messages = db.session.scalars(
        select(DbTournamentMatchChatMessage)
        .filter_by(
            tournament_id=tournament_id,
            match_id=match_id,
        )
        .order_by(DbTournamentMatchChatMessage.created_at.asc())
    ).all()
    return [db_match_chat_message_to_model(item) for item in db_messages]


def post_match_chat_message(
    chat: MatchChatRef,
    actor_user_id: UserID,
    body: str,
    *,
    actor_is_admin_or_referee: bool = False,
) -> Result[MatchChatMessage, str]:
    match_result = _get_writable_db_match(
        chat, actor_user_id, actor_is_admin_or_referee
    )
    if match_result.is_err():
        return Err(match_result.unwrap_err())
    db_match = match_result.unwrap()

    body = body.strip()
    body_error = _get_body_error(body)
    if body_error is not None:
        return Err(body_error)

    now = datetime.utcnow()
    db_message = DbTournamentMatchChatMessage(
        generate_uuid7(),
        chat.tournament_id,
        chat.match_id,
        actor_user_id,
        body,
        now,
    )
    db.session.add(db_message)

    append_audit_log(
        actor_user_id=actor_user_id,
        subject=AuditObject(object_type='match', object_id=chat.match_id),
        action='chat_message_posted',
        payload={'body_preview': body[:120]},
        created_at=now,
    )
    match_chat_message_posted.send(
        None, db_match=db_match, actor_user_id=actor_user_id, body=body
    )

    db.session.commit()
    return Ok(db_match_chat_message_to_model(db_message))


def _get_writable_db_match(
    chat: MatchChatRef,
    actor_user_id: UserID,
    actor_is_admin_or_referee: bool,
) -> Result[DbTournamentMatch, str]:
    # Lock the tournament shared: a message does not wait for others,
    # but the tournament cannot be deleted while it is written.
    db_tournament = lock_tournament_of_party(
        chat.party_id, chat.tournament_id, shared=True
    )
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))
    status = TournamentStatus(db_tournament.status)
    check = check_action(status, TournamentAction.post_match_chat)
    if check.is_err():
        return Err(check.unwrap_err())

    db_match = db.session.scalar(
        select(DbTournamentMatch).filter_by(
            id=chat.match_id, tournament_id=chat.tournament_id
        )
    )
    if db_match is None:
        return Err(gettext('Unknown match.'))

    if not can_user_access_match_chat(
        chat, actor_user_id, is_admin_or_referee=actor_is_admin_or_referee
    ):
        return Err(gettext('You are not allowed to write in this match chat.'))

    return Ok(db_match)


def _get_body_error(body: str) -> str | None:
    if not body:
        return gettext('The message must not be empty.')
    if len(body) > 2000:
        return gettext('The message is too long.')
    return None
