"""
byceps.services.tournament.team_member_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Members of a captain-managed team: add, remove, hand over the captaincy.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result

from .coin_service import (
    charge_coins_for_tournament_registration,
)
from .coin_participant_refunds import release_team_member
from .dbmodels import (
    DbTournamentTeamMember,
)
from .eligibility import (
    check_user_added_by_other,
)
from .models import (
    CoinChargeMode,
    ParticipantID,
    TeamMemberRole,
    Tournament,
    TournamentID,
)
from .registration_service import (
    ensure_registration_is_registered,
)
from .registration_validation import (
    get_max_team_member_count,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
)
from .team_captain_service import (
    count_team_members,
    get_managed_draft_team,
)
from .team_parts_membership import add_team_member


def add_team_member_by_captain(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    member_user: User,
    initiator: User,
) -> Result[None, str]:
    team_result = get_managed_draft_team(
        party_id, tournament_id, participant_id, initiator
    )
    if team_result.is_err():
        return Err(team_result.unwrap_err())
    tournament, _ = team_result.unwrap()

    member_error = _check_user_can_join_team(
        party_id, tournament_id, tournament, participant_id, member_user
    )
    if member_error is not None:
        return Err(member_error)

    charge_result = _charge_coins_for_added_team_member(
        party_id, tournament, member_user.id, initiator
    )
    if charge_result.is_err():
        return Err(charge_result.unwrap_err())

    ensure_registration_is_registered(tournament_id, member_user.id)
    add_team_member(
        participant_id, member_user.id, TeamMemberRole.player, datetime.utcnow()
    )

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_member_added_by_captain',
        payload={'member_user_id': str(member_user.id)},
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(None)


def _check_user_can_join_team(
    party_id: PartyID,
    tournament_id: TournamentID,
    tournament: Tournament,
    participant_id: ParticipantID,
    member_user: User,
) -> str | None:
    """Return why the user cannot join the team, or `None` if they can."""
    user_check = check_user_added_by_other(party_id, tournament_id, member_user)
    if user_check.is_err():
        return user_check.unwrap_err()

    return _check_team_not_full(tournament, participant_id)


def _check_team_not_full(
    tournament: Tournament, participant_id: ParticipantID
) -> str | None:
    max_team_member_count = get_max_team_member_count(tournament)
    if max_team_member_count is not None:
        member_count = count_team_members(participant_id)
        if int(member_count or 0) >= max_team_member_count:
            return gettext('This team is already full.')

    return None


def _charge_coins_for_added_team_member(
    party_id: PartyID,
    tournament: Tournament,
    member_user_id: UserID,
    initiator: User,
) -> Result[Any, str]:
    if tournament.coin_charge_mode != CoinChargeMode.all_members:
        return Ok(None)

    return charge_coins_for_tournament_registration(
        party_id,
        tournament,
        member_user_id,
        created_by_user_id=initiator.id,
    )


def assign_team_captain_by_captain(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    member_user_id: UserID,
    initiator: User,
) -> Result[None, str]:
    team_result = get_managed_draft_team(
        party_id, tournament_id, participant_id, initiator
    )
    if team_result.is_err():
        return Err(team_result.unwrap_err())
    _, db_participant = team_result.unwrap()

    if db_participant.manager_user_id == member_user_id:
        return Ok(None)

    db_member = _find_team_member(participant_id, member_user_id)
    if db_member is None:
        return Err(gettext('Unknown team member.'))

    db_current_captain_member = db.session.scalar(
        select(DbTournamentTeamMember).filter_by(
            participant_id=participant_id,
            role=TeamMemberRole.captain.value,
        )
    )
    if db_current_captain_member is None:
        return Err(gettext('The current captain could not be determined.'))

    db_current_captain_member.role = TeamMemberRole.player.value
    db_member.role = TeamMemberRole.captain.value
    db_participant.manager_user_id = member_user_id

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_captain_changed_by_captain',
        payload={
            'old_captain_user_id': str(initiator.id),
            'new_captain_user_id': str(member_user_id),
        },
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(None)


def remove_team_member_by_captain(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    member_user_id: UserID,
    initiator: User,
) -> Result[None, str]:
    team_result = get_managed_draft_team(
        party_id, tournament_id, participant_id, initiator
    )
    if team_result.is_err():
        return Err(team_result.unwrap_err())
    tournament, db_participant = team_result.unwrap()

    db_member = _find_team_member(participant_id, member_user_id)
    if db_member is None:
        return Err(gettext('Unknown team member.'))
    if db_member.role == TeamMemberRole.captain.value:
        return Err(
            gettext('As captain, you cannot remove yourself from the team.')
        )

    db.session.delete(db_member)
    release_team_member(tournament, db_participant, member_user_id, initiator)
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_member_removed_by_captain',
        payload={'member_user_id': str(member_user_id)},
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(None)


def _find_team_member(
    participant_id: ParticipantID, user_id: UserID
) -> DbTournamentTeamMember | None:
    return db.session.scalar(
        select(DbTournamentTeamMember).filter_by(
            participant_id=participant_id,
            user_id=user_id,
        )
    )
