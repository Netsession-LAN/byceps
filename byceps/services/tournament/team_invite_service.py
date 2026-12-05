"""
byceps.services.tournament.team_invite_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Joining a team by invite code; showing and regenerating the code.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result

from .coin_service import (
    charge_coins_for_tournament_registration,
)
from .dbmodels import (
    DbTournamentParticipant,
)
from .models import (
    CoinChargeMode,
    Participant,
    ParticipantID,
    ParticipantType,
    RegistrationMode,
    TeamMemberRole,
    Tournament,
    TournamentID,
)
from .registration_service import (
    ensure_registration_is_registered,
    generate_unique_invite_code_for_tournament,
)
from .registration_validation import (
    get_max_team_member_count,
)
from .models import AuditObject
from .roster_lock import get_participant_locked_error, get_roster_lock_error
from .signals import announce_participant_registered
from .service_helpers import (
    append_audit_log,
    db_participant_to_model,
    db_tournament_to_model,
)
from .team_captain_service import (
    count_team_members,
    find_db_managed_team_participant,
    get_managed_draft_team,
)
from .team_parts_membership import add_team_member
from .tournament_queries import ACTIVE_PARTICIPANT_STATUS_VALUES
from .tournament_situation import lock_tournament_of_party
from .tourney_registration_checks import validate_user_can_enter_tournament


def join_team_by_invite_code(
    party_id: PartyID,
    tournament_id: TournamentID,
    invite_code: str,
    user: User,
) -> Result[Participant, str]:
    tournament_result = _get_tournament_to_join_team_in(
        party_id, tournament_id, user
    )
    if tournament_result.is_err():
        return Err(tournament_result.unwrap_err())
    tournament = tournament_result.unwrap()

    team_result = _find_joinable_team_by_invite_code(
        tournament_id, tournament, invite_code
    )
    if team_result.is_err():
        return Err(team_result.unwrap_err())
    db_participant = team_result.unwrap()

    locked_error = get_participant_locked_error(db_participant)
    if locked_error is not None:
        return Err(locked_error)

    charge_result = _charge_invite_join_coins_if_required(
        party_id, tournament, user
    )
    if charge_result.is_err():
        return Err(charge_result.unwrap_err())

    now = datetime.utcnow()
    ensure_registration_is_registered(tournament_id, user.id)
    add_team_member(db_participant.id, user.id, TeamMemberRole.player, now)
    announce_participant_registered(
        tournament_id, user.id, db_participant.id, now
    )
    db.session.commit()

    return Ok(db_participant_to_model(db_participant))


def _get_tournament_to_join_team_in(
    party_id: PartyID, tournament_id: TournamentID, user: User
) -> Result[Tournament, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    tournament = db_tournament_to_model(db_tournament)
    if tournament.registration_mode == RegistrationMode.solo:
        return Err(gettext('This tournament only allows solo registrations.'))

    roster_lock_error = get_roster_lock_error(tournament)
    if roster_lock_error is not None:
        return Err(roster_lock_error)

    entry_error = validate_user_can_enter_tournament(
        tournament, user.id, check_capacity=False, joins_existing_team=True
    )
    if entry_error is not None:
        return Err(entry_error)

    return Ok(tournament)


def _find_joinable_team_by_invite_code(
    tournament_id: TournamentID, tournament: Tournament, invite_code: str
) -> Result[DbTournamentParticipant, str]:
    db_participant = db.session.scalar(
        select(DbTournamentParticipant).filter_by(
            tournament_id=tournament_id,
            invite_code=invite_code.strip(),
            type=ParticipantType.team.value,
        )
    )
    if db_participant is None:
        return Err(gettext('Unknown invite code.'))
    if db_participant.status not in ACTIVE_PARTICIPANT_STATUS_VALUES:
        return Err(gettext('This team cannot be joined.'))
    max_team_member_count = get_max_team_member_count(tournament)
    if max_team_member_count is not None:
        member_count = count_team_members(db_participant.id)
        if int(member_count or 0) >= max_team_member_count:
            return Err(gettext('This team is already full.'))

    return Ok(db_participant)


def _charge_invite_join_coins_if_required(
    party_id: PartyID, tournament: Tournament, user: User
) -> Result[None, str]:
    if tournament.coin_charge_mode != CoinChargeMode.all_members:
        return Ok(None)

    charge_result = charge_coins_for_tournament_registration(
        party_id,
        tournament,
        user.id,
        created_by_user_id=user.id,
    )
    if charge_result.is_err():
        return Err(charge_result.unwrap_err())

    return Ok(None)


def get_team_invite_code_for_manager(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    manager_user_id: UserID,
) -> Result[str, str]:
    db_participant = find_db_managed_team_participant(
        party_id, tournament_id, participant_id, manager_user_id
    )
    if db_participant is None:
        return Err(
            gettext('Team not found, or you are not allowed to manage it.')
        )

    if not db_participant.invite_code:
        return Err(gettext('There is no invite code for this team.'))

    return Ok(db_participant.invite_code)


def regenerate_team_invite_code_for_manager(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    initiator: User,
) -> Result[str, str]:
    team_result = get_managed_draft_team(
        party_id, tournament_id, participant_id, initiator
    )
    if team_result.is_err():
        return Err(team_result.unwrap_err())
    _, db_participant = team_result.unwrap()

    invite_code = generate_unique_invite_code_for_tournament(tournament_id)
    db_participant.invite_code = invite_code

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_invite_code_regenerated',
        payload={},
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(invite_code)
