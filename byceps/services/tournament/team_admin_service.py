"""
byceps.services.tournament.team_admin_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Team management by tournament admins.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext, lazy_gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .coin_service import (
    charge_coins_for_tournament_registration,
    refund_coins_for_tournament_registration_if_available,
)
from .dbmodels import (
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from .models import (
    CoinChargeMode,
    NewTeam,
    Participant,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    RegistrationState,
    TeamMemberID,
    TeamMemberRole,
    Tournament,
    TournamentID,
)
from .registration_service import (
    ensure_registration_is_registered,
    generate_unique_invite_code_for_tournament,
    set_registration_state_for_user,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_participant_to_model,
    db_tournament_to_model,
)
from .team_admin_checks import (
    _check_team_admin_tournament_state,
    _check_team_member_addable_by_admin,
    _check_team_registration_by_admin,
)
from .team_coins_and_readiness import (
    reset_ready_if_incomplete,
)
from .tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
    find_db_tournament_for_party,
    get_draft_tournament,
)


PARTICIPANTS_DRAFT_ONLY_MESSAGE = lazy_gettext(
    'Participants can only be managed in draft.'
)


def create_team_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    team: NewTeam,
    captain_user: User,
    initiator: User,
) -> Result[Participant, str]:
    tournament_result = _get_team_admin_tournament(party_id, tournament_id)
    if tournament_result.is_err():
        return Err(tournament_result.unwrap_err())
    tournament = tournament_result.unwrap()
    registration_check = _check_team_registration_by_admin(
        party_id, tournament_id, tournament, captain_user.id
    )
    if registration_check.is_err():
        return registration_check

    charge_result = charge_coins_for_tournament_registration(
        party_id,
        tournament,
        captain_user.id,
        created_by_user_id=initiator.id,
    )
    if charge_result.is_err():
        return Err(charge_result.unwrap_err())

    now = datetime.utcnow()
    db_participant = _add_db_team(tournament_id, team, captain_user.id, now)
    ensure_registration_is_registered(tournament_id, captain_user.id)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=db_participant.id
        ),
        action='team_created_by_admin',
        payload={'captain_user_id': str(captain_user.id)},
        created_at=now,
    )
    db.session.commit()

    return Ok(db_participant_to_model(db_participant))


def add_team_member_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    member_user: User,
    initiator: User,
) -> Result[None, str]:
    tournament_result = _get_team_admin_tournament(party_id, tournament_id)
    if tournament_result.is_err():
        return Err(tournament_result.unwrap_err())
    tournament = tournament_result.unwrap()

    db_participant = _find_active_db_team(participant_id, tournament_id)
    if db_participant is None:
        return Err(_unknown_team_message())

    member_check = _check_team_member_addable_by_admin(
        party_id, tournament_id, tournament, participant_id, member_user.id
    )
    if member_check.is_err():
        return member_check

    charge_result = _charge_team_member_coins_if_required(
        party_id, tournament, member_user, initiator
    )
    if charge_result.is_err():
        return charge_result

    _add_team_member(tournament_id, participant_id, member_user, initiator)
    db.session.commit()

    return Ok(None)


def _add_team_member(
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    member_user: User,
    initiator: User,
) -> None:
    db.session.add(
        DbTournamentTeamMember(
            TeamMemberID(generate_uuid7()),
            participant_id,
            member_user.id,
            TeamMemberRole.player,
            datetime.utcnow(),
        )
    )
    ensure_registration_is_registered(tournament_id, member_user.id)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_member_added_by_admin',
        payload={'member_user_id': str(member_user.id)},
        created_at=datetime.utcnow(),
    )


def remove_team_member_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    member_user_id: UserID,
    initiator: User,
) -> Result[None, str]:
    tournament_result = get_draft_tournament(
        party_id, tournament_id, str(PARTICIPANTS_DRAFT_ONLY_MESSAGE)
    )
    if tournament_result.is_err():
        return Err(tournament_result.unwrap_err())
    tournament = tournament_result.unwrap()

    db_participant = _find_active_db_team(participant_id, tournament_id)
    if db_participant is None:
        return Err(_unknown_team_message())

    member_result = _find_removable_db_team_member(
        participant_id, member_user_id
    )
    if member_result.is_err():
        return Err(member_result.unwrap_err())

    db.session.delete(member_result.unwrap())
    set_registration_state_for_user(
        tournament_id, member_user_id, RegistrationState.canceled
    )
    refund_coins_for_tournament_registration_if_available(
        party_id, tournament, member_user_id, created_by_user_id=initiator.id
    )
    reset_ready_if_incomplete(
        db_participant, tournament.team_size, tournament.substitute_count
    )
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_member_removed_by_admin',
        payload={'member_user_id': str(member_user_id)},
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(None)


def assign_team_captain_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    member_user_id: UserID,
    initiator: User,
) -> Result[None, str]:
    tournament_result = _get_team_admin_tournament(party_id, tournament_id)
    if tournament_result.is_err():
        return Err(tournament_result.unwrap_err())

    db_participant = _find_active_db_team(participant_id, tournament_id)
    if db_participant is None:
        return Err(_unknown_team_message())

    if db_participant.manager_user_id == member_user_id:
        return Ok(None)

    members_result = _find_captain_swap_members(participant_id, member_user_id)
    if members_result.is_err():
        return Err(members_result.unwrap_err())
    db_member, db_current_captain_member = members_result.unwrap()

    old_captain_user_id = db_participant.manager_user_id
    db_current_captain_member.role = TeamMemberRole.player.value
    db_member.role = TeamMemberRole.captain.value
    db_participant.manager_user_id = member_user_id

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_captain_changed_by_admin',
        payload=_build_captain_change_payload(
            old_captain_user_id, member_user_id
        ),
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(None)


def _get_team_admin_tournament(
    party_id: PartyID, tournament_id: TournamentID
) -> Result[Tournament, str]:
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    tournament = db_tournament_to_model(db_tournament)
    state_error = _check_team_admin_tournament_state(tournament)
    if state_error is not None:
        return Err(state_error)

    return Ok(tournament)


def _add_db_team(
    tournament_id: TournamentID,
    team: NewTeam,
    captain_user_id: UserID,
    now: datetime,
) -> DbTournamentParticipant:
    invite_code = generate_unique_invite_code_for_tournament(tournament_id)
    db_participant = DbTournamentParticipant(
        ParticipantID(generate_uuid7()),
        tournament_id,
        ParticipantType.team,
        team.name.strip(),
        now,
        logo_url=team.logo_url.strip() if team.logo_url else None,
        manager_user_id=captain_user_id,
        status=ParticipantStatus.forming,
        invite_code=invite_code,
    )
    db.session.add(db_participant)
    db.session.add(
        DbTournamentTeamMember(
            TeamMemberID(generate_uuid7()),
            db_participant.id,
            captain_user_id,
            TeamMemberRole.captain,
            now,
        )
    )
    return db_participant


def _find_removable_db_team_member(
    participant_id: ParticipantID, member_user_id: UserID
) -> Result[DbTournamentTeamMember, str]:
    db_member = db.session.scalar(
        select(DbTournamentTeamMember).filter_by(
            participant_id=participant_id,
            user_id=member_user_id,
        )
    )
    if db_member is None:
        return Err(gettext('Unknown team member.'))
    if db_member.role == TeamMemberRole.captain.value:
        return Err(gettext('The captain cannot be removed from the team.'))

    return Ok(db_member)


def _find_active_db_team(
    participant_id: ParticipantID, tournament_id: TournamentID
) -> DbTournamentParticipant | None:
    return db.session.scalar(
        select(DbTournamentParticipant)
        .filter_by(
            id=participant_id,
            tournament_id=tournament_id,
            type=ParticipantType.team.value,
        )
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )


def _charge_team_member_coins_if_required(
    party_id: PartyID,
    tournament: Tournament,
    member_user: User,
    initiator: User,
) -> Result[None, str]:
    if tournament.coin_charge_mode != CoinChargeMode.all_members:
        return Ok(None)

    charge_result = charge_coins_for_tournament_registration(
        party_id,
        tournament,
        member_user.id,
        created_by_user_id=initiator.id,
    )
    if charge_result.is_err():
        return Err(charge_result.unwrap_err())

    return Ok(None)


def _find_captain_swap_members(
    participant_id: ParticipantID, member_user_id: UserID
) -> Result[tuple[DbTournamentTeamMember, DbTournamentTeamMember], str]:
    db_member = db.session.scalar(
        select(DbTournamentTeamMember).filter_by(
            participant_id=participant_id,
            user_id=member_user_id,
        )
    )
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

    return Ok((db_member, db_current_captain_member))


def _build_captain_change_payload(
    old_captain_user_id: UserID | None, new_captain_user_id: UserID
) -> dict[str, str | None]:
    return {
        'old_captain_user_id': (
            str(old_captain_user_id) if old_captain_user_id else None
        ),
        'new_captain_user_id': str(new_captain_user_id),
    }


def _unknown_team_message() -> str:
    return gettext('Unknown team.')
