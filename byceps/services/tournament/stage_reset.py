"""
byceps.services.tournament.stage_reset
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Resetting a stage deletes its matches with their results, so that it
can be generated anew. A stage that takes the whole tournament field
also loses the seeds of its participants. Stages fed by qualifiers keep
them: there, seeds break the ties of the earlier stages, and generating
the stage again seeds it by their results anyway. The groups the stage
builder creates keep them as well, as the seeds belong to the whole
preliminary round.

Refused for completed and canceled tournaments and as long as a stage
that takes qualifiers from this stage has matches.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentStage,
)
from .models import (
    AuditObject,
    ParticipantID,
    StageID,
    StageStatus,
    TournamentID,
    TournamentStatus,
)
from .service_helpers import append_audit_log
from .stage_activation import delete_stage_matches
from .stage_service import parse_source_stage_ids
from .tournament_queries import find_db_tournament_for_party


def reset_stage(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    initiator: User,
) -> Result[None, str]:
    """Delete the matches of the stage with their results."""
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    db_stage = db.session.scalar(
        select(DbTournamentStage).filter_by(
            id=stage_id, tournament_id=tournament_id
        )
    )
    if db_tournament is None or db_stage is None:
        return Err(gettext('Unknown stage.'))

    match_count = _count_matches(stage_id)
    error = _check_reset_allowed(db_tournament, db_stage, match_count)
    if error is not None:
        return Err(error)

    participant_ids = _get_participant_ids(stage_id)
    delete_stage_matches(stage_id)
    cleared_seed_count = _clear_seeds(db_stage, participant_ids)
    db_stage.status = StageStatus.draft.value

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='stage', object_id=stage_id),
        action='stage_reset',
        payload={
            'match_count': match_count,
            'cleared_seed_count': cleared_seed_count,
        },
        created_at=datetime.utcnow(),
    )
    db.session.commit()
    return Ok(None)


def _check_reset_allowed(
    db_tournament: DbTournament, db_stage: DbTournamentStage, match_count: int
) -> str | None:
    if db_tournament.status in {
        TournamentStatus.closed.value,
        TournamentStatus.canceled.value,
    }:
        return gettext('Completed or canceled tournaments cannot be reset.')
    if not match_count:
        return gettext('This stage has no matches that could be reset.')
    if _has_generated_following_stage(db_stage):
        return gettext(
            'A following stage was already generated from this stage. '
            'Reset that stage first.'
        )
    return None


def _count_matches(stage_id: StageID) -> int:
    return (
        db.session.scalar(
            select(db.func.count(DbTournamentMatch.id)).filter_by(
                stage_id=stage_id
            )
        )
        or 0
    )


def _has_generated_following_stage(db_stage: DbTournamentStage) -> bool:
    db_other_stages = db.session.scalars(
        select(DbTournamentStage)
        .filter_by(tournament_id=db_stage.tournament_id)
        .filter(DbTournamentStage.id != db_stage.id)
    ).all()
    return any(
        db_stage.id
        in parse_source_stage_ids(
            (db_other_stage.settings_json or {}).get(
                'qualifier_source_stage_ids'
            )
        )
        and _count_matches(db_other_stage.id) > 0
        for db_other_stage in db_other_stages
    )


def _get_participant_ids(stage_id: StageID) -> set[ParticipantID]:
    participant_ids = db.session.scalars(
        select(DbTournamentMatchSlot.participant_id)
        .join(
            DbTournamentMatch,
            DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
        )
        .filter(DbTournamentMatch.stage_id == stage_id)
    ).all()
    return {
        participant_id
        for participant_id in participant_ids
        if participant_id is not None
    }


def _clear_seeds(
    db_stage: DbTournamentStage, participant_ids: set[ParticipantID]
) -> int:
    settings = db_stage.settings_json or {}
    if settings.get('participant_source_mode', 'tournament') != 'tournament':
        return 0

    db_participants = db.session.scalars(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=db_stage.tournament_id)
        .filter(DbTournamentParticipant.id.in_(participant_ids))
        .filter(DbTournamentParticipant.seed.is_not(None))
    ).all()
    for db_participant in db_participants:
        db_participant.seed = None
    return len(db_participants)
