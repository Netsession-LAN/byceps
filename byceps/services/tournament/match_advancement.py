"""
byceps.services.tournament.match_advancement
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Winners and losers move on to their next matches; byes advance automatically.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
)
from .double_grand_final import (
    update_optional_double_grand_final_state,
)
from .engines.base import StageEngine
from .engines.registry import (
    find_stage_engine,
)
from .match_advancement_byes import (
    _Bye,
    _find_bye,
)
from .match_advancement_slots import (
    _apply_downstream_slot_updates,
    _build_winner_slot_updates,
    _find_loser_participant_id,
    _SourceMatchOutcome,
    _split_downstream_slots,
)
from .match_ready import announce_match_ready
from .models import (
    MatchID,
    MatchResultID,
    MatchState,
    ParticipantID,
    Stage,
    StageType,
    TournamentID,
)
from .swiss_stage import (
    seed_swiss_follow_up_rounds,
)


def auto_advance_byes(
    tournament_id: TournamentID, stage: Stage, *, engine: StageEngine
) -> None:
    while True:
        progressed = False
        db_matches = db.session.scalars(
            select(DbTournamentMatch)
            .filter_by(tournament_id=tournament_id, stage_id=stage.id)
            .filter(
                DbTournamentMatch.state.in_(
                    [MatchState.pending.value, MatchState.ready.value]
                )
            )
            .order_by(
                DbTournamentMatch.round_no.asc(),
                DbTournamentMatch.match_no.asc(),
            )
        ).all()
        for db_match in db_matches:
            if _auto_advance_bye_match(stage, db_match, engine=engine):
                progressed = True
        db.session.flush()
        if not progressed:
            return


def auto_advance_byes_after_match(
    tournament_id: TournamentID,
    stage: Stage,
    match_id: MatchID,
    *,
    engine: StageEngine,
) -> None:
    """Let byes advance after a match has been completed.

    Only the matches fed by that match can have become byes, and then
    the ones fed by those – so only they are looked at, not every open
    match of the stage. Swiss has no feeding slots; its rounds are
    looked at as a whole.
    """
    if stage.type == StageType.swiss:
        auto_advance_byes(tournament_id, stage, engine=engine)
        return

    pending_match_ids = _find_fed_match_ids(match_id)
    while pending_match_ids:
        db_match = db.session.get(DbTournamentMatch, pending_match_ids.pop(0))
        if db_match is None or db_match.state not in _BYE_CANDIDATE_STATES:
            continue
        if _auto_advance_bye_match(stage, db_match, engine=engine):
            db.session.flush()
            pending_match_ids.extend(_find_fed_match_ids(db_match.id))


_BYE_CANDIDATE_STATES = frozenset(
    {MatchState.pending.value, MatchState.ready.value}
)


def _find_fed_match_ids(match_id: MatchID) -> list[MatchID]:
    """Return the IDs of the matches with a slot fed by the match."""
    source_slot_ids = select(DbTournamentMatchSlot.id).filter_by(
        match_id=match_id
    )
    return list(
        db.session.scalars(
            select(DbTournamentMatchSlot.match_id)
            .filter(
                DbTournamentMatchSlot.source_match_slot_id.in_(source_slot_ids)
            )
            .distinct()
        ).all()
    )


def _auto_advance_bye_match(
    stage: Stage,
    db_match: DbTournamentMatch,
    *,
    engine: StageEngine,
) -> bool:
    """Complete the match as walkover if it is a bye; return whether it was."""
    db_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter_by(match_id=db_match.id)
        .order_by(DbTournamentMatchSlot.slot_no.asc())
    ).all()

    bye = _find_bye(db_slots)
    if bye is None:
        return False

    _complete_bye_match(stage, db_match, bye, engine=engine)
    return True


def _complete_bye_match(
    stage: Stage,
    db_match: DbTournamentMatch,
    bye: _Bye,
    *,
    engine: StageEngine,
) -> None:
    winner_slot_no, winner_participant_id, is_empty_match = bye

    db_result = DbTournamentMatchResult(
        MatchResultID(generate_uuid7()),
        db_match.id,
        datetime.utcnow(),
        winner_slot=winner_slot_no,
        score_json={
            'walkover': True,
            'empty_match': is_empty_match,
        },
        ranking_json={},
        submitted_by_user_id=None,
    )
    db.session.add(db_result)
    db_match.state = MatchState.completed.value
    db_match.updated_at = datetime.utcnow()

    advance_stage_from_match(
        stage=stage,
        source_match_id=db_match.id,
        winner_participant_id=winner_participant_id,
        engine=engine,
    )
    update_optional_double_grand_final_state(
        stage=stage, source_match_id=db_match.id
    )


def advance_stage_from_match(
    *,
    stage: Stage,
    source_match_id: MatchID,
    winner_participant_id: ParticipantID | None,
    engine: StageEngine | None = None,
) -> None:
    if engine is None:
        engine = find_stage_engine(stage.type)
    if engine is None:
        return

    if stage.type == StageType.swiss:
        _advance_swiss_stage(stage.tournament_id, stage)
        return

    source_slot = db.session.scalar(
        select(DbTournamentMatchSlot).filter_by(
            match_id=source_match_id, slot_no=1
        )
    )
    if source_slot is None:
        return

    _advance_from_source_slot(
        stage=stage,
        source_match_id=source_match_id,
        source_slot=source_slot,
        winner_participant_id=winner_participant_id,
        engine=engine,
    )


def _advance_from_source_slot(
    *,
    stage: Stage,
    source_match_id: MatchID,
    source_slot: DbTournamentMatchSlot,
    winner_participant_id: ParticipantID | None,
    engine: StageEngine,
) -> None:
    outcome = _load_source_match_outcome(source_match_id, winner_participant_id)
    loser_participant_id = _find_loser_participant_id(
        outcome.slots, winner_participant_id
    )

    downstream_db_slots = db.session.scalars(
        select(DbTournamentMatchSlot).filter_by(
            source_match_slot_id=source_slot.id
        )
    ).all()
    downstream_winner_slots, downstream_loser_slots = _split_downstream_slots(
        downstream_db_slots
    )

    updates = _build_winner_slot_updates(
        stage, engine, outcome, downstream_winner_slots
    )
    updates.extend(
        (
            match_id,
            slot_no,
            loser_participant_id,
        )
        for match_id, slot_no in downstream_loser_slots
    )
    ready_match_ids = _apply_downstream_slot_updates(
        stage.tournament_id, updates
    )
    db.session.flush()

    _announce_still_ready_matches(ready_match_ids)


def _load_source_match_outcome(
    source_match_id: MatchID, winner_participant_id: ParticipantID | None
) -> _SourceMatchOutcome:
    source_match_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter_by(match_id=source_match_id)
        .order_by(DbTournamentMatchSlot.slot_no.asc())
    ).all()
    return _SourceMatchOutcome(
        match_id=source_match_id,
        slots=list(source_match_slots),
        winner_participant_id=winner_participant_id,
    )


def _announce_still_ready_matches(
    ready_match_ids: set[MatchID],
) -> None:
    for match_id in ready_match_ids:
        db_match = db.session.get(DbTournamentMatch, match_id)
        if db_match is None or db_match.state != MatchState.ready.value:
            continue

        announce_match_ready(db_match)


def _advance_swiss_stage(tournament_id: TournamentID, stage: Stage) -> None:
    ready_match_ids = (
        seed_swiss_follow_up_rounds(
            tournament_id=tournament_id,
            stage=stage,
        )
        or []
    )
    for match_id in ready_match_ids:
        db_match = db.session.get(DbTournamentMatch, match_id)
        if db_match is None:
            continue
        announce_match_ready(db_match)
