"""
byceps.services.tournament.stage_builder_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Stage builder: creating the stages of a planned tournament format.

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
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentStage,
)
from .ffa_stage_builder_plan import (
    build_ffa_stage_builder_plan,
)
from .match_schedule import (
    build_pending_structure_match_specs_for_stage,
    persist_generated_matches,
)
from .models import (
    Stage,
    StageBuilderStructure,
    StageID,
    TournamentID,
    TournamentMode,
)
from .service_helpers import (
    db_stage_to_model,
)
from .stage_builder_parts import (
    audit_created_stages,
    duel_main_stage_settings,
    duel_preliminary_settings,
    StageTiming,
    validate_duel_builder_input,
)
from .stage_grand_final import GRAND_FINAL_SETTING_KEY
from .stage_builder_limits import get_participant_limit_error
from .tournament_situation import TournamentAction, lock_tournament_for


def build_stage_builder_plan(
    party_id: PartyID,
    tournament_id: TournamentID,
    structure: StageBuilderStructure,
    timing: StageTiming,
    initiator: User,
) -> Result[list[Stage], str]:
    mode_result = _get_tournament_mode_for_builder(
        party_id, tournament_id, structure
    )
    if mode_result.is_err():
        return Err(mode_result.unwrap_err())
    tournament_mode = mode_result.unwrap()

    if tournament_mode == TournamentMode.ffa:
        return build_ffa_stage_builder_plan(
            party_id, tournament_id, structure, timing, initiator
        )

    if tournament_mode != TournamentMode.duel:
        return Err(
            gettext('The templates do not support this tournament mode.')
        )

    return _build_duel_stage_builder_plan(
        tournament_id, structure, timing, initiator
    )


def _get_tournament_mode_for_builder(
    party_id: PartyID,
    tournament_id: TournamentID,
    structure: StageBuilderStructure,
) -> Result[TournamentMode, str]:
    """Lock the tournament and return its mode, if the stage builder may
    plan it."""
    lock_result = lock_tournament_for(
        party_id, tournament_id, TournamentAction.build_stages
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament = lock_result.unwrap()

    existing_stage_count = db.session.scalar(
        select(db.func.count(DbTournamentStage.id)).filter_by(
            tournament_id=tournament_id
        )
    )
    if existing_stage_count:
        return Err(
            gettext(
                'A template can only be applied to a tournament without stages.'
            )
        )

    limit_error = get_participant_limit_error(
        db_tournament.participant_limit, structure
    )
    if limit_error is not None:
        return Err(limit_error)

    return Ok(TournamentMode(db_tournament.mode))


def _build_duel_stage_builder_plan(
    tournament_id: TournamentID,
    structure: StageBuilderStructure,
    timing: StageTiming,
    initiator: User,
) -> Result[list[Stage], str]:
    input_error = validate_duel_builder_input(structure, timing)
    if input_error is not None:
        return Err(input_error)

    now = datetime.utcnow()
    preliminary_stage = _create_duel_preliminary_stage(
        tournament_id, structure, timing, now
    )
    main_stage = _create_duel_main_stage(
        tournament_id, structure, timing, preliminary_stage, now
    )
    created_stages = [
        stage for stage in (preliminary_stage, main_stage) if stage is not None
    ]

    if preliminary_stage is not None:
        structure_result = _add_main_stage_structure(
            tournament_id, main_stage, structure
        )
        if structure_result.is_err():
            return structure_result

    audit_created_stages(created_stages, initiator, now)
    db.session.commit()

    return Ok([db_stage_to_model(stage) for stage in created_stages])


def _create_duel_preliminary_stage(
    tournament_id: TournamentID,
    structure: StageBuilderStructure,
    timing: StageTiming,
    now: datetime,
) -> DbTournamentStage | None:
    preliminary_type = structure.preliminary_type
    if preliminary_type is None:
        return None

    preliminary_stage = DbTournamentStage(
        StageID(generate_uuid7()),
        tournament_id,
        1,
        preliminary_type,
        gettext('Preliminary round'),
        now,
        settings_json=duel_preliminary_settings(structure, timing),
    )
    db.session.add(preliminary_stage)
    return preliminary_stage


def _create_duel_main_stage(
    tournament_id: TournamentID,
    structure: StageBuilderStructure,
    timing: StageTiming,
    preliminary_stage: DbTournamentStage | None,
    now: datetime,
) -> DbTournamentStage:
    main_stage = DbTournamentStage(
        StageID(generate_uuid7()),
        tournament_id,
        2 if preliminary_stage is not None else 1,
        structure.main_stage_type,
        gettext('Main stage'),
        now,
        settings_json=duel_main_stage_settings(
            structure, preliminary_stage, timing
        ),
    )
    db.session.add(main_stage)
    return main_stage


def _add_main_stage_structure(
    tournament_id, main_stage, structure: StageBuilderStructure
) -> Result[None, str]:
    """With a preliminary, the main stage gets its (still empty) matches
    right away, so the bracket can be shown before qualifiers are known."""
    # Ensure the newly created stage row exists before inserting
    # structure-only matches that reference its `stage_id`.
    db.session.flush()

    pending_specs_result = build_pending_structure_match_specs_for_stage(
        tournament_id=tournament_id,
        stage_type=structure.main_stage_type,
        participant_count=structure.main_stage_size,
        stage_settings={GRAND_FINAL_SETTING_KEY: structure.grand_final.value},
    )
    if pending_specs_result.is_err():
        return Err(pending_specs_result.unwrap_err())

    persist_generated_matches(
        tournament_id=tournament_id,
        stage_id=main_stage.id,
        specs=pending_specs_result.unwrap(),
    )
    return Ok(None)
