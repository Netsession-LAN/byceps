"""
byceps.services.tournament.match_schedule
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Times of matches: schedule of generated rounds, rescheduling, storing generated matches.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from flask_babel import gettext
from sqlalchemy import select
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from .engines.base import MatchSpec, SlotSpec
from .engines.registry import (
    find_stage_engine,
)
from .match_schedule_generated import (
    schedule_generated_matches as schedule_generated_matches,
)
from .models import (
    Match,
    MatchID,
    MatchSlotID,
    MatchState,
    ParticipantID,
    Stage,
    StageID,
    StageStatus,
    StageType,
    TournamentID,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_match_to_model,
    parse_source_outcome,
)
from .signals import match_rescheduled
from .stage_service import (
    get_stage_setting_int,
)
from .tournament_queries import (
    find_db_tournament_for_party,
)


log = structlog.get_logger()


def build_pending_structure_match_specs_for_stage(
    *,
    tournament_id: TournamentID,
    stage_type: StageType,
    participant_count: int,
) -> Result[list[MatchSpec], str]:
    engine = find_stage_engine(stage_type)
    if engine is None:
        return Err(
            gettext('There is no match generation for this stage type yet.')
        )

    preview_stage = Stage(
        id=StageID(generate_uuid7()),
        tournament_id=tournament_id,
        order_no=1,
        type=stage_type,
        name='Preview',
        settings={},
        status=StageStatus.draft,
    )
    preview_participant_ids = [
        ParticipantID(generate_uuid7()) for _ in range(participant_count)
    ]
    generated_specs_result = engine.generate(
        preview_stage, preview_participant_ids
    )
    if generated_specs_result.is_err():
        return Err(generated_specs_result.unwrap_err())

    pending_specs = [
        _to_pending_match_spec(spec) for spec in generated_specs_result.unwrap()
    ]

    return Ok(pending_specs)


def _to_pending_match_spec(spec: MatchSpec) -> MatchSpec:
    """Return the match spec without participants."""
    return MatchSpec(
        round_no=spec.round_no,
        match_no=spec.match_no,
        state='pending',
        slots=[
            SlotSpec(
                slot_no=slot.slot_no,
                participant_id=None,
                source_match_no=slot.source_match_no,
                source_outcome=slot.source_outcome,
            )
            for slot in spec.slots
        ],
    )


@dataclass(frozen=True, kw_only=True)
class MatchReschedule:
    """The new time of a match, and why it was moved."""

    scheduled_at: datetime
    comment: str
    correlation_id: str | None = None


def reschedule_match(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    initiator: User,
    reschedule: MatchReschedule,
) -> Result[Match, str]:
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    comment = reschedule.comment.strip()
    if not comment:
        return Err(gettext('Please enter a comment.'))

    db_match_result = _find_reschedulable_db_match(tournament_id, match_id)
    if db_match_result.is_err():
        return Err(db_match_result.unwrap_err())
    db_match = db_match_result.unwrap()

    scheduled_at = reschedule.scheduled_at
    db_match.scheduled_at = scheduled_at
    db_match.updated_at = datetime.utcnow()

    _append_match_rescheduled_audit_log(
        initiator, match_id, reschedule, comment
    )

    match_rescheduled.send(
        None,
        db_match=db_match,
        actor_user_id=initiator.id,
        scheduled_at=scheduled_at,
    )

    db.session.commit()

    log.info(
        'tournament.match_rescheduled',
        tournament_id=str(tournament_id),
        match_id=str(match_id),
        actor_user_id=str(initiator.id),
        correlation_id=reschedule.correlation_id,
    )

    return Ok(db_match_to_model(db_match))


def _append_match_rescheduled_audit_log(
    initiator: User,
    match_id: MatchID,
    reschedule: MatchReschedule,
    comment: str,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='match', object_id=match_id),
        action='match_rescheduled',
        payload={
            'scheduled_at': reschedule.scheduled_at.isoformat(),
            'comment': comment,
            'correlation_id': reschedule.correlation_id,
        },
        created_at=datetime.utcnow(),
    )


def _find_reschedulable_db_match(
    tournament_id: TournamentID, match_id: MatchID
) -> Result[DbTournamentMatch, str]:
    db_match = db.session.scalar(
        select(DbTournamentMatch).filter_by(
            id=match_id, tournament_id=tournament_id
        )
    )
    if db_match is None:
        return Err(gettext('Unknown match.'))
    if db_match.state == MatchState.completed.value:
        return Err(gettext('Completed matches cannot be rescheduled.'))

    return Ok(db_match)


def persist_generated_matches(
    *,
    tournament_id: TournamentID,
    stage_id: StageID,
    specs: list[MatchSpec],
    match_settings_by_round_and_match_no: (
        dict[tuple[int, int], dict[str, Any]] | None
    ) = None,
) -> list[Match]:
    now = datetime.utcnow()
    match_id_by_match_no: dict[int, MatchID] = {}
    source_slot_id_by_match_no: dict[int, MatchSlotID] = {}
    created_matches: list[DbTournamentMatch] = []

    for spec in specs:
        db_match = DbTournamentMatch(
            MatchID(generate_uuid7()),
            tournament_id,
            stage_id,
            spec.round_no,
            spec.match_no,
            now,
            state=MatchState(spec.state),
            settings_json=_get_generated_match_settings(
                match_settings_by_round_and_match_no, spec
            ),
        )
        db.session.add(db_match)
        created_matches.append(db_match)
        match_id_by_match_no[spec.match_no] = db_match.id

    db.session.flush()

    for spec in specs:
        _persist_generated_match_slots(
            spec, match_id_by_match_no, source_slot_id_by_match_no
        )

    db.session.flush()
    return [db_match_to_model(item) for item in created_matches]


def _get_generated_match_settings(
    match_settings_by_round_and_match_no: (
        dict[tuple[int, int], dict[str, Any]] | None
    ),
    spec: MatchSpec,
) -> dict[str, Any]:
    return dict(
        (match_settings_by_round_and_match_no or {}).get(
            (spec.round_no, spec.match_no), {}
        )
    )


def _persist_generated_match_slots(
    spec: MatchSpec,
    match_id_by_match_no: dict[int, MatchID],
    source_slot_id_by_match_no: dict[int, MatchSlotID],
) -> None:
    for slot in spec.slots:
        source_slot_id = None
        if slot.source_match_no is not None:
            source_slot_id = source_slot_id_by_match_no.get(
                slot.source_match_no
            )
        db_slot = DbTournamentMatchSlot(
            MatchSlotID(generate_uuid7()),
            match_id_by_match_no[spec.match_no],
            slot.slot_no,
            participant_id=slot.participant_id,
            source_match_slot_id=source_slot_id,
            source_outcome=parse_source_outcome(slot.source_outcome),
        )
        db.session.add(db_slot)
        if slot.slot_no == 1:
            source_slot_id_by_match_no[spec.match_no] = db_slot.id


def build_round_starts_at_schedule(
    *,
    tournament_starts_at: datetime | None,
    stage: Stage,
    round_match_counts: dict[int, int],
) -> dict[int, datetime]:
    if tournament_starts_at is None or not round_match_counts:
        return {}

    match_duration_minutes = get_stage_setting_int(
        stage.settings, 'match_duration_minutes', minimum=1
    )
    if match_duration_minutes is None:
        return {}

    max_matches_per_round = get_stage_setting_int(
        stage.settings, 'max_matches_per_round', minimum=1
    )
    break_between_rounds_minutes = get_stage_setting_int(
        stage.settings,
        'break_between_rounds_minutes',
        minimum=0,
        fallback=0,
    )

    schedule: dict[int, datetime] = {}
    round_starts_at = tournament_starts_at
    for round_no in sorted(round_match_counts.keys()):
        match_count = round_match_counts[round_no]
        if match_count < 1:
            continue

        schedule[round_no] = round_starts_at
        max_concurrent_matches = max_matches_per_round or match_count
        wave_count = (
            match_count + max_concurrent_matches - 1
        ) // max_concurrent_matches
        round_starts_at += timedelta(
            minutes=(wave_count * match_duration_minutes)
            + break_between_rounds_minutes
        )

    return schedule
