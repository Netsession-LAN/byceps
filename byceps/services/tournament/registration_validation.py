"""
byceps.services.tournament.registration_validation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Checks of registration mode, team size and substitutes, and of the stage types allowed for a registration mode.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.util.result import Err, Ok, Result

from . import domain_service
from .dbmodels import (
    DbTournamentTeamMember,
)
from .models import (
    Participant,
    ParticipantID,
    ParticipantType,
    RegistrationMode,
    StageType,
    TeamMember,
    Tournament,
    TournamentMode,
)
from .service_helpers import (
    db_team_member_to_model,
)


def is_stage_type_compatible_with_registration_mode(
    stage_type: StageType, registration_mode: RegistrationMode
) -> bool:
    return _is_stage_type_compatible_with_registration_mode(
        stage_type, registration_mode
    )


def get_team_members_for_participants(
    participant_ids: set[ParticipantID],
) -> dict[ParticipantID, list[TeamMember]]:
    if not participant_ids:
        return {}

    db_members = db.session.scalars(
        select(DbTournamentTeamMember).filter(
            DbTournamentTeamMember.participant_id.in_(participant_ids)
        )
    ).all()

    members_by_participant_id: dict[ParticipantID, list[TeamMember]] = (
        defaultdict(list)
    )
    for db_member in db_members:
        members_by_participant_id[db_member.participant_id].append(
            db_team_member_to_model(db_member)
        )
    return dict(members_by_participant_id)


def validate_team_size_for_registration_mode(
    *,
    registration_mode: RegistrationMode,
    team_size: int | None,
) -> Result[None, str]:
    if team_size is None:
        return Err(gettext('Please specify a team size.'))

    if team_size < 1 or team_size > 20:
        return Err(gettext('The team size must be between 1 and 20.'))

    if registration_mode == RegistrationMode.solo and team_size != 1:
        return Err(gettext('With solo registration, the team size must be 1.'))

    return Ok(None)


def validate_substitute_count_for_registration_mode(
    *,
    registration_mode: RegistrationMode,
    substitute_count: int | None,
) -> Result[None, str]:
    if substitute_count is None:
        return Err(gettext('Please specify the number of substitutes.'))

    if substitute_count < 0 or substitute_count > 20:
        return Err(
            gettext('The number of substitutes must be between 0 and 20.')
        )

    if registration_mode == RegistrationMode.solo and substitute_count != 0:
        return Err(gettext('Solo registration has no substitutes.'))

    return Ok(None)


def get_max_team_member_count(tournament: Tournament) -> int | None:
    if tournament.team_size is None:
        return None

    return tournament.team_size + (tournament.substitute_count or 0)


def validate_mode_for_registration_mode(
    *,
    mode: TournamentMode,
    registration_mode: RegistrationMode,
) -> Result[None, str]:
    _ = mode
    _ = registration_mode
    return Ok(None)


def _is_stage_type_compatible_with_registration_mode(
    stage_type: StageType,
    registration_mode: RegistrationMode,
) -> bool:
    _ = stage_type
    _ = registration_mode
    return True


def validate_bracket_ready_team_sizes(
    tournament: Tournament, participants: list[Participant]
) -> Result[None, str]:
    if tournament.team_size is None:
        return Ok(None)

    bracket_ready_teams = _select_bracket_ready_teams(participants)
    if not bracket_ready_teams:
        return Ok(None)

    invalid_team_names = _get_incomplete_team_names(
        tournament, bracket_ready_teams
    )
    if not invalid_team_names:
        return Ok(None)

    return Err(
        gettext(
            'These teams do not have the required size: %(names)s. ',
            names=_shorten_team_names(invalid_team_names),
        )
        + domain_service.describe_required_team_size(
            tournament.team_size, tournament.substitute_count
        )
    )


def _select_bracket_ready_teams(
    participants: list[Participant],
) -> list[Participant]:
    return [
        participant
        for participant in domain_service.select_bracket_ready_participants(
            participants
        )
        if participant.type == ParticipantType.team
    ]


def _get_incomplete_team_names(
    tournament: Tournament, teams: list[Participant]
) -> list[str]:
    team_members_by_participant_id = get_team_members_for_participants(
        {participant.id for participant in teams}
    )
    return [
        participant.name
        for participant in teams
        if not domain_service.is_team_member_count_complete(
            len(team_members_by_participant_id.get(participant.id, [])),
            tournament.team_size,
            tournament.substitute_count,
        )
    ]


def _shorten_team_names(team_names: list[str]) -> str:
    shown_names = ', '.join(team_names[:3])
    if len(team_names) > 3:
        shown_names += ', ...'
    return shown_names
