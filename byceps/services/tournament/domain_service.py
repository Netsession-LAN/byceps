"""
byceps.services.tournament.domain_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

from flask_babel import gettext

from byceps.util.result import Err, Ok, Result

from .models import (
    MatchState,
    Participant,
    ParticipantStatus,
    Stage,
    Tournament,
    TournamentMode,
    TournamentStatus,
)


def validate_registration_open(
    tournament: Tournament, now: datetime
) -> Result[None, str]:
    if tournament.status != TournamentStatus.draft:
        return Err(
            gettext(
                'Registration is only possible while the tournament is a draft.'
            )
        )

    if not tournament.registration_open:
        return Err(gettext('The registration is closed.'))

    if (
        tournament.registration_deadline is not None
        and now > tournament.registration_deadline
    ):
        return Err(gettext('The registration deadline has passed.'))

    return Ok(None)


def get_deregistration_status_error(tournament: Tournament) -> str | None:
    if tournament.status == TournamentStatus.closed:
        return gettext(
            'Withdrawing is no longer possible because the tournament is '
            'closed.'
        )

    if tournament.status == TournamentStatus.canceled:
        return gettext(
            'Withdrawing is no longer possible because the tournament has been '
            'canceled.'
        )

    if tournament.status != TournamentStatus.draft:
        return gettext(
            'Withdrawing is no longer possible because the tournament is '
            'already live.'
        )

    return None


def validate_publishable(
    tournament: Tournament,
    stages: list[Stage],
    participants: list[Participant],
) -> Result[None, str]:
    if tournament.status != TournamentStatus.draft:
        return Err(gettext('Only draft tournaments can be published.'))

    if not stages:
        return Err(gettext('At least one stage is required.'))

    if len(select_bracket_ready_participants(participants)) < 2:
        return Err(gettext('At least two ready participants are required.'))

    return Ok(None)


# Participant statuses an admin may set directly; dropping, eliminating and
# checking in have their own actions with their own consequences.
ADMIN_SETTABLE_PARTICIPANT_STATUSES = (
    ParticipantStatus.forming,
    ParticipantStatus.ready,
    ParticipantStatus.locked,
)


def is_team_member_count_complete(
    member_count: int, team_size: int, substitute_count: int | None
) -> bool:
    """A team is complete with the team size up to team size plus
    substitutes."""
    return team_size <= member_count <= team_size + (substitute_count or 0)


def describe_required_team_size(
    team_size: int, substitute_count: int | None
) -> str:
    if not substitute_count:
        return gettext(
            'Required team size: %(team_size)s.', team_size=team_size
        )
    return gettext(
        'Required team size: %(team_size)s '
        '(up to %(max_size)s with substitutes).',
        team_size=team_size,
        max_size=team_size + substitute_count,
    )


def select_bracket_ready_participants(
    participants: list[Participant],
) -> list[Participant]:
    eligible_statuses = {
        ParticipantStatus.ready,
        ParticipantStatus.checked_in,
        ParticipantStatus.locked,
    }
    return [p for p in participants if p.status in eligible_statuses]


def select_ready_participants(
    participants: list[Participant],
) -> list[Participant]:
    return [p for p in participants if p.status == ParticipantStatus.ready]


def can_actor_report_match_result(
    tournament_mode: TournamentMode,
    actor_is_admin_or_referee: bool,
    is_match_participant_manager: bool,
) -> bool:
    if tournament_mode == TournamentMode.ffa:
        return actor_is_admin_or_referee

    return actor_is_admin_or_referee or is_match_participant_manager


def determine_post_report_state(
    tournament_mode: TournamentMode,
    actor_is_admin_or_referee: bool,
    reports_agree: bool,
) -> MatchState:
    if actor_is_admin_or_referee:
        return MatchState.completed

    if tournament_mode == TournamentMode.ffa:
        return MatchState.needs_admin_review

    if reports_agree:
        return MatchState.completed

    return MatchState.pending_confirmation
