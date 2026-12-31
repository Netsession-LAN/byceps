"""
byceps.services.tournament.knockout_preliminary.ranker
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Ranks knockout preliminary rounds for the qualification of the next
stage (registered with `stage_ranking.register_stage_ranker`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentStage,
)
from byceps.services.tournament.models import (
    MatchState,
    ParticipantID,
    TournamentID,
)
from byceps.util.result import Err, Ok, Result

from .round_ranking import (
    get_winner_id,
    rank_by_round_reached,
    RankedMatch,
    RankedParticipant,
)
from .settings import is_knockout_preliminary


def rank_knockout_preliminary(
    db_stage: DbTournamentStage, tournament_id: TournamentID
) -> Result[list[ParticipantID], str] | None:
    """Return the ranking of a knockout preliminary round, or `None` for
    any other stage."""
    if not is_knockout_preliminary(db_stage.type, db_stage.settings_json):
        return None

    db_matches = db.session.scalars(
        select(DbTournamentMatch).filter_by(
            stage_id=db_stage.id, tournament_id=tournament_id
        )
    ).all()
    completion_error = _get_completion_error(db_matches)
    if completion_error is not None:
        return Err(completion_error)

    matches = _load_ranked_matches(db_matches)
    participant_ids = {pid for m in matches for pid in m.participant_ids}
    if not participant_ids:
        return Err('contains no participants.')

    return Ok(
        rank_by_round_reached(matches, _load_participants(participant_ids))
    )


def _get_completion_error(db_matches) -> str | None:
    if not db_matches:
        return 'no matches generated yet.'
    if any(m.state != MatchState.completed.value for m in db_matches):
        return 'is not fully completed yet.'
    return None


def _load_ranked_matches(db_matches) -> list[RankedMatch]:
    match_ids = [db_match.id for db_match in db_matches]
    slots_by_match_id = defaultdict(list)
    for db_slot in db.session.scalars(
        select(DbTournamentMatchSlot).filter(
            DbTournamentMatchSlot.match_id.in_(match_ids)
        )
    ):
        slots_by_match_id[db_slot.match_id].append(db_slot)
    winner_slot_by_match_id = dict(
        db.session.execute(
            select(
                DbTournamentMatchResult.match_id,
                DbTournamentMatchResult.winner_slot,
            ).filter(DbTournamentMatchResult.match_id.in_(match_ids))
        ).all()
    )
    return [
        _to_ranked_match(
            db_match,
            slots_by_match_id[db_match.id],
            winner_slot_by_match_id.get(db_match.id),
        )
        for db_match in db_matches
    ]


def _to_ranked_match(db_match, db_slots, winner_slot) -> RankedMatch:
    participant_ids_by_slot_no = {
        db_slot.slot_no: db_slot.participant_id for db_slot in db_slots
    }
    return RankedMatch(
        round_no=db_match.round_no,
        participant_ids=[
            pid for pid in participant_ids_by_slot_no.values() if pid
        ],
        winner_id=get_winner_id(participant_ids_by_slot_no, winner_slot),
        is_for_third_place=bool(db_slots)
        and all(
            db_slot.source_match_slot_id is not None
            and db_slot.source_outcome == 'loser'
            for db_slot in db_slots
        ),
    )


def _load_participants(participant_ids) -> list[RankedParticipant]:
    db_participants = db.session.scalars(
        select(DbTournamentParticipant).filter(
            DbTournamentParticipant.id.in_(participant_ids)
        )
    ).all()
    return [
        RankedParticipant(
            participant_id=db_participant.id,
            seed=db_participant.seed,
            created_at=db_participant.created_at,
        )
        for db_participant in db_participants
    ]
