"""
byceps.services.tournament.seed_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Seeds of participants for match generation.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentParticipant,
    DbTournamentStage,
)
from .generation_participants import (
    get_stage_generation_participants,
)
from .models import (
    Participant,
    ParticipantID,
    Stage,
    StageID,
    TournamentID,
)
from .seed_order import apply_seed_order
from .seed_resolution import (
    _normalize_manual_seeds,
    _resolve_final_seed_participant_ids,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_participant_to_model,
    db_stage_to_model,
)
from .field_membership import filter_field
from .tournament_queries import ACTIVE_PARTICIPANT_STATUS_VALUES
from .tournament_situation import TournamentAction, lock_tournament_for


def _get_active_db_participants(
    tournament_id: TournamentID,
) -> Sequence[DbTournamentParticipant]:
    return db.session.scalars(
        filter_field(
            select(DbTournamentParticipant)
            .filter_by(tournament_id=tournament_id)
            .filter(
                DbTournamentParticipant.status.in_(
                    ACTIVE_PARTICIPANT_STATUS_VALUES
                )
            )
            .order_by(DbTournamentParticipant.created_at.asc()),
            {tournament_id},
        )
    ).all()


def set_participant_seed(
    party_id: PartyID,
    tournament_id: TournamentID,
    participant_id: ParticipantID,
    seed: int,
    initiator: User,
) -> Result[Participant, str]:
    if seed < 1:
        return Err(gettext('The seed must be at least 1.'))

    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.manage_participants
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())

    db_participants = _get_active_db_participants(tournament_id)
    db_participants_by_id = {item.id: item for item in db_participants}
    db_participant = db_participants_by_id.get(participant_id)
    if db_participant is None:
        return Err(gettext('Unknown participant.'))

    seeded_participants = _get_other_seeded_participants(
        db_participants, participant_id
    )

    seed_error = _check_seed_assignable(
        seed, len(db_participants), len(seeded_participants) + 1
    )
    if seed_error is not None:
        return Err(seed_error)

    insertion_index = seed - 1
    seeded_participants.insert(insertion_index, db_participant)
    _renumber_participant_seeds(seeded_participants)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(
            object_type='participant', object_id=participant_id
        ),
        action='participant_seed_set',
        payload={'seed': seed},
        created_at=datetime.utcnow(),
    )

    db.session.commit()
    return Ok(db_participant_to_model(db_participant))


def _get_other_seeded_participants(
    db_participants: Sequence[DbTournamentParticipant],
    participant_id: ParticipantID,
) -> list[DbTournamentParticipant]:
    return sorted(
        (
            item
            for item in db_participants
            if item.id != participant_id and item.seed is not None
        ),
        key=lambda item: (item.seed, item.created_at),
    )


def _check_seed_assignable(
    seed: int, active_participant_count: int, max_assignable_seed: int
) -> str | None:
    if seed > active_participant_count:
        return gettext(
            'The seed must not be greater than the number of active '
            'participants.'
        )

    if seed > max_assignable_seed:
        return gettext(
            'Seeds must be assigned without gaps. '
            'The next free manual seed is %(seed)s.',
            seed=max_assignable_seed,
        )

    return None


def _renumber_participant_seeds(
    seeded_participants: list[DbTournamentParticipant],
) -> None:
    for index, item in enumerate(seeded_participants, start=1):
        item.seed = index


@dataclass(frozen=True, kw_only=True)
class StageSeedChoices:
    """The seeds chosen by an admin before generating a stage."""

    auto_seed_participant_ids: list[ParticipantID]
    manual_seed_by_participant_id: dict[ParticipantID, int]


def check_stage_generation_seeds(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    seed_choices: StageSeedChoices,
) -> Result[None, str]:
    """Check the seeds chosen for a generation without setting them.

    The generation sets them (`StageMatchGenerationOptions`), so that a
    refused generation leaves the seeds as they were.
    """
    selection_result = _load_stage_generation_seed_selection(
        party_id, tournament_id, stage_id
    )
    if selection_result.is_err():
        return Err(selection_result.unwrap_err())
    stage, selected_participants = selection_result.unwrap()

    seed_order_result = _resolve_seed_order(
        stage, selected_participants, seed_choices
    )
    if seed_order_result.is_err():
        return Err(seed_order_result.unwrap_err())

    return Ok(None)


def _set_stage_generation_seeds(
    party_id: PartyID,
    tournament_id: TournamentID,
    stage_id: StageID,
    seed_choices: StageSeedChoices,
    initiator: User | None,
) -> Result[list[Participant], str]:
    """Set the seeds without committing, for callers that are part of a
    larger transaction. Without an initiator, the system sets them."""
    selection_result = _load_stage_generation_seed_selection(
        party_id, tournament_id, stage_id
    )
    if selection_result.is_err():
        return Err(selection_result.unwrap_err())
    stage, selected_participants = selection_result.unwrap()

    seed_order_result = _resolve_seed_order(
        stage, selected_participants, seed_choices
    )
    if seed_order_result.is_err():
        return Err(seed_order_result.unwrap_err())
    final_participant_ids, manual_seed_count = seed_order_result.unwrap()

    now = datetime.utcnow()
    seed_error = apply_seed_order(tournament_id, final_participant_ids)
    if seed_error is not None:
        return Err(seed_error)

    _append_stage_generation_seeds_audit_log(
        initiator,
        stage_id,
        participant_count=len(final_participant_ids),
        manual_seed_count=manual_seed_count,
        now=now,
    )

    participants_by_id = {p.id: p for p in selected_participants}
    return Ok([participants_by_id[pid] for pid in final_participant_ids])


def _resolve_seed_order(
    stage: Stage,
    selected_participants: list[Participant],
    seed_choices: StageSeedChoices,
) -> Result[tuple[list[ParticipantID], int], str]:
    """Return the participant IDs in seed order and the number of manual
    seeds."""
    selected_participant_ids = {
        participant.id for participant in selected_participants
    }
    final_participant_ids_result = _resolve_final_seed_participant_ids(
        stage,
        selected_participants,
        selected_participant_ids,
        seed_choices.auto_seed_participant_ids,
        seed_choices.manual_seed_by_participant_id,
    )
    if final_participant_ids_result.is_err():
        return Err(final_participant_ids_result.unwrap_err())

    normalized_manual_seed_by_participant_id = _normalize_manual_seeds(
        seed_choices.manual_seed_by_participant_id, selected_participant_ids
    )
    return Ok(
        (
            final_participant_ids_result.unwrap(),
            len(normalized_manual_seed_by_participant_id),
        )
    )


def _load_stage_generation_seed_selection(
    party_id: PartyID, tournament_id: TournamentID, stage_id: StageID
) -> Result[tuple[Stage, list[Participant]], str]:
    db_stage = db.session.scalar(
        select(DbTournamentStage).filter_by(
            id=stage_id, tournament_id=tournament_id
        )
    )
    if db_stage is None:
        return Err(gettext('Unknown stage.'))

    stage = db_stage_to_model(db_stage)
    selected_participants_result = get_stage_generation_participants(
        party_id, tournament_id, stage_id
    )
    if selected_participants_result.is_err():
        return Err(selected_participants_result.unwrap_err())

    selected_participants = selected_participants_result.unwrap()
    if len(selected_participants) < 2:
        return Err(gettext('Too few participants for the seed assignment.'))

    return Ok((stage, selected_participants))


def _append_stage_generation_seeds_audit_log(
    initiator: User | None,
    stage_id: StageID,
    *,
    participant_count: int,
    manual_seed_count: int,
    now: datetime,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id if initiator is not None else None,
        subject=AuditObject(object_type='stage', object_id=stage_id),
        action='stage_generation_seeds_set',
        payload={
            'participant_count': participant_count,
            'manual_seed_count': manual_seed_count,
        },
        created_at=now,
    )
