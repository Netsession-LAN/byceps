"""
byceps.services.tournament.divisions.hooks
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

What divisions change in the tournament core, through its extension
points. For a tournament without divisions, every hook leaves the
decision to the core.

- The stage of a division draws the participants of that division only.
- Its rounds start at the start of the division, if it has one.
- The check-in window of a division (if it has one) applies to its
    participants and to its stage.
- While the tournament runs, admins may still change the field in the
    divisions whose stage has not been drawn yet.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.checkin_windows import CheckinWindow
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import (
    Participant,
    ParticipantID,
    Stage,
    StageID,
    Tournament,
    TournamentStatus,
)
from byceps.services.tournament.participant_sources import (
    ParticipantSelector,
    ParticipantSourceRequest,
)
from byceps.util.result import Ok, Result

from .division_queries import (
    find_division_for_participant,
    find_division_for_stage,
    get_divisions,
    get_member_ids,
    has_divisions,
    is_division_drawn,
)
from .models import Division, DivisionID


def find_stage_selector(stage: Stage) -> ParticipantSelector | None:
    """The stage of a division draws its participants only."""
    division = find_division_for_stage(stage.id)
    if division is None:
        return None

    return _build_division_selector(division.id)


def _build_division_selector(division_id: DivisionID) -> ParticipantSelector:
    def select_division_participants(
        request: ParticipantSourceRequest,
    ) -> Result[list[Participant], str]:
        member_ids = get_member_ids(division_id)
        return Ok(
            [
                participant
                for participant in request.eligible_participants
                if participant.id in member_ids
            ]
        )

    return select_division_participants


def find_stage_start(_tournament: Tournament, stage: Stage) -> datetime | None:
    division = find_division_for_stage(stage.id)
    return division.starts_at if division is not None else None


def find_checkin_window(
    _tournament: Tournament,
    stage_id: StageID | None,
    participant_id: ParticipantID | None,
) -> CheckinWindow | None:
    """The window of the participant's division, else of the stage's."""
    if participant_id is not None:
        division = find_division_for_participant(participant_id)
    elif stage_id is not None:
        division = find_division_for_stage(stage_id)
    else:
        division = None

    if division is None or not division.has_own_checkin:
        return None

    return CheckinWindow(
        open_at=division.checkin_open_at, close_at=division.checkin_close_at
    )


def decide_field_change(
    tournament: Tournament, participant_id: ParticipantID | None
) -> bool | None:
    """While the tournament runs, the field may change in divisions that
    have not been drawn yet."""
    if tournament.status != TournamentStatus.live or not has_divisions(
        tournament.id
    ):
        return None

    if participant_id is None:
        return any(
            _is_open(division) for division in get_divisions(tournament.id)
        )

    if _has_been_drawn(participant_id):
        return False
    division = find_division_for_participant(participant_id)
    return division is None or _is_open(division)


def _is_open(division: Division) -> bool:
    return not is_division_drawn(division)


def _has_been_drawn(participant_id: ParticipantID) -> bool:
    return (
        db.session.scalar(
            select(
                select(DbTournamentMatchSlot.id)
                .join(
                    DbTournamentMatch,
                    DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
                )
                .filter(DbTournamentMatchSlot.participant_id == participant_id)
                .exists()
            )
        )
        or False
    )
