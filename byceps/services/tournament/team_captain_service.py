"""
byceps.services.tournament.team_captain_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Teams managed by their captain: create, update, ready state.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, UTC

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .coin_service import (
    charge_coins_for_tournament_registration,
)
from .dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from .models import (
    Participant,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    RegistrationMode,
    TeamMemberRole,
    Tournament,
    TournamentID,
    TournamentStatus,
)
from .participant_state import (
    refresh_match_states_for_participant_readiness,
)
from .registration_service import (
    ensure_registration_is_registered,
    generate_unique_invite_code_for_tournament,
)
from .models import AuditObject
from .roster_lock import get_participant_locked_error, get_roster_lock_error
from .signals import announce_participant_registered
from .tournament_settings import clean_text
from .service_helpers import (
    append_audit_log,
    db_participant_to_model,
    db_tournament_to_model,
)
from .tournament_situation import (
    lock_tournament_for,
    lock_tournament_of_party,
    TournamentAction,
)
from .team_captain_service_ready import (
    _check_team_ready_state_change,
    count_team_members as count_team_members,
)
from .team_parts_membership import add_team_member
from .tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
    find_db_tournament_for_party,
    get_draft_tournament,
)
from .tourney_registration_checks import (
    hand_over_registration_beyond_limit,
    validate_user_can_enter_tournament,
)


def create_team_for_captain(
    party_id: PartyID,
    tournament_id: TournamentID,
    user: User,
    team_name: str,
    *,
    team_logo_url: str | None = None,
) -> Result[Participant, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    tournament = db_tournament_to_model(db_tournament)
    creation_error = _get_team_creation_error(tournament, user)
    if creation_error is not None:
        return Err(creation_error)

    charge_result = charge_coins_for_tournament_registration(
        party_id,
        tournament,
        user.id,
        created_by_user_id=user.id,
    )
    if charge_result.is_err():
        return Err(charge_result.unwrap_err())

    db_participant = _create_team_with_captain(
        tournament_id, user, team_name, team_logo_url
    )
    hand_over_registration_beyond_limit(tournament, db_participant.id)
    db.session.commit()

    return Ok(db_participant_to_model(db_participant))


def _get_team_creation_error(tournament: Tournament, user: User) -> str | None:
    if tournament.registration_mode == RegistrationMode.solo:
        return gettext('This tournament only allows solo registrations.')

    roster_lock_error = get_roster_lock_error(tournament)
    if roster_lock_error is not None:
        return roster_lock_error

    return validate_user_can_enter_tournament(
        tournament, user.id, check_capacity=True
    )


def _create_team_with_captain(
    tournament_id: TournamentID,
    user: User,
    team_name: str,
    team_logo_url: str | None,
) -> DbTournamentParticipant:
    now = datetime.utcnow()
    invite_code = generate_unique_invite_code_for_tournament(tournament_id)
    db_participant = DbTournamentParticipant(
        ParticipantID(generate_uuid7()),
        tournament_id,
        ParticipantType.team,
        team_name.strip(),
        now,
        logo_url=clean_text(team_logo_url),
        manager_user_id=user.id,
        status=ParticipantStatus.forming,
        invite_code=invite_code,
    )
    db.session.add(db_participant)
    add_team_member(db_participant.id, user.id, TeamMemberRole.captain, now)
    ensure_registration_is_registered(tournament_id, user.id, created_at=now)

    append_audit_log(
        actor_user_id=user.id,
        subject=AuditObject(
            object_type='participant', object_id=db_participant.id
        ),
        action='team_created',
        payload={'invite_code': invite_code},
        created_at=now,
    )
    announce_participant_registered(
        tournament_id, user.id, db_participant.id, now
    )

    return db_participant


@dataclass(frozen=True, kw_only=True)
class TeamUpdate:
    """New name and, if it is to be replaced, logo of a team."""

    name: str
    logo_url: str | None = None
    replace_logo: bool = False


def update_managed_team_for_captain(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    initiator: User,
    update: TeamUpdate,
) -> Result[Participant, str]:
    managed_team_result = _load_managed_team_for_captain(
        party_id, tournament_id, participant_id, initiator.id
    )
    if managed_team_result.is_err():
        return Err(managed_team_result.unwrap_err())
    _, tournament, db_participant = managed_team_result.unwrap()

    if tournament.status == TournamentStatus.live:
        return _update_live_team_logo_for_captain(
            db_participant, initiator, update
        )

    return _update_team_for_captain(db_participant, initiator, update)


def _update_live_team_logo_for_captain(
    db_participant: DbTournamentParticipant,
    initiator: User,
    update: TeamUpdate,
) -> Result[Participant, str]:
    if not update.replace_logo:
        return Err(
            gettext(
                'While the tournament is running, only the team logo can be '
                'changed.'
            )
        )

    db_participant.logo_url = clean_text(update.logo_url)

    return _commit_participant_change(
        db_participant,
        db_participant.id,
        initiator,
        'team_logo_updated_by_captain_while_live',
        {
            'logo_url': db_participant.logo_url,
            'replace_logo': update.replace_logo,
        },
    )


def _update_team_for_captain(
    db_participant: DbTournamentParticipant,
    initiator: User,
    update: TeamUpdate,
) -> Result[Participant, str]:
    team_name_clean = update.name.strip()
    if not team_name_clean:
        return Err(gettext('A team name is required.'))

    db_participant.name = team_name_clean
    if update.replace_logo:
        db_participant.logo_url = clean_text(update.logo_url)

    return _commit_participant_change(
        db_participant,
        db_participant.id,
        initiator,
        'team_updated_by_captain',
        {
            'team_name': team_name_clean,
            'logo_url': db_participant.logo_url,
            'replace_logo': update.replace_logo,
        },
    )


def _load_managed_team_for_captain(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    captain_user_id: UserID,
) -> Result[
    tuple[
        DbTournament,
        Tournament,
        DbTournamentParticipant,
    ],
    str,
]:
    # Locked like any change of the field: the captain's change waits
    # for one that happens at the same time (e.g. going live, which
    # withdraws the teams that are not ready) and sees its outcome.
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament = lock_result.unwrap()
    tournament = db_tournament_to_model(db_tournament)

    db_participant = find_db_managed_team_participant(
        party_id, tournament_id, participant_id, captain_user_id
    )
    if db_participant is None:
        return Err(
            gettext('Team not found, or you are not allowed to manage it.')
        )

    locked_error = get_participant_locked_error(db_participant)
    if locked_error is not None:
        return Err(locked_error)

    return Ok((db_tournament, tournament, db_participant))


def find_managed_team_for_user(
    party_id: PartyID, tournament_id: TournamentID, user_id: UserID
) -> Participant | None:
    if find_db_tournament_for_party(party_id, tournament_id) is None:
        return None

    db_participant = db.session.scalar(
        select(DbTournamentParticipant)
        .filter_by(
            tournament_id=tournament_id,
            type=ParticipantType.team.value,
            manager_user_id=user_id,
        )
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )
    if db_participant is None:
        return None

    return db_participant_to_model(db_participant)


def set_managed_team_ready_state(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    initiator: User,
    *,
    ready: bool,
) -> Result[Participant, str]:
    managed_team_result = _load_managed_team_for_captain(
        party_id, tournament_id, participant_id, initiator.id
    )
    if managed_team_result.is_err():
        return Err(managed_team_result.unwrap_err())
    db_tournament, tournament, db_participant = managed_team_result.unwrap()

    ready_state_error = _check_team_ready_state_change(
        tournament, participant_id, ready=ready
    )
    if ready_state_error is not None:
        return Err(ready_state_error)

    db_participant.status = (
        ParticipantStatus.ready.value
        if ready
        else ParticipantStatus.forming.value
    )

    refresh_match_states_for_participant_readiness(
        db_tournament, participant_id
    )

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='team_ready_state_set_by_captain',
        payload={'ready': ready},
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(db_participant_to_model(db_participant))


def find_db_managed_team_participant(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    manager_user_id: UserID,
) -> DbTournamentParticipant | None:
    if find_db_tournament_for_party(party_id, tournament_id) is None:
        return None

    return db.session.scalar(
        select(DbTournamentParticipant)
        .filter_by(
            id=participant_id,
            tournament_id=tournament_id,
            type=ParticipantType.team.value,
            manager_user_id=manager_user_id,
        )
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )


def _commit_participant_change(
    db_participant: DbTournamentParticipant,
    participant_id: ParticipantID,
    initiator: User,
    action: str,
    payload: dict,
) -> Result[Participant, str]:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action=action,
        payload=payload,
        created_at=datetime.now(UTC).replace(tzinfo=None),
    )
    db.session.commit()

    return Ok(db_participant_to_model(db_participant))


def get_managed_draft_team(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    initiator: User,
) -> Result[tuple[Tournament, DbTournamentParticipant], str]:
    """Lock the tournament like a registration on the site, then return
    it, if it is a draft, and a team the initiator may manage."""
    lock_tournament_of_party(party_id, tournament_id)
    tournament_result = get_draft_tournament(
        party_id, tournament_id, gettext('Teams can only be managed in draft.')
    )
    if tournament_result.is_err():
        return Err(tournament_result.unwrap_err())
    tournament = tournament_result.unwrap()

    roster_lock_error = get_roster_lock_error(tournament)
    if roster_lock_error is not None:
        return Err(roster_lock_error)

    db_participant = find_db_managed_team_participant(
        party_id, tournament_id, participant_id, initiator.id
    )
    if db_participant is None:
        return Err(
            gettext('Team not found, or you are not allowed to manage it.')
        )

    locked_error = get_participant_locked_error(db_participant)
    if locked_error is not None:
        return Err(locked_error)

    return Ok((tournament, db_participant))
