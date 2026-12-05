"""
byceps.services.tournament.blueprints.admin.seeding_tab
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The context of the tab "Seeding": the chosen stage, its seeding and
generation form – or why it cannot be drawn now.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from byceps.services.tournament.checkin_service import (
    CheckinPhase,
    get_checkin_phase,
)
from byceps.services.tournament.generation_participants import (
    get_stage_generation_participants,
)
from byceps.services.tournament.stage_drawn import (
    is_main_stage_seeding_locked,
)
from byceps.services.tournament.tournament_queries import (
    get_stages_for_tournament,
)

from .stage_builder_flatout2_generation import is_flatout2_stage_type
from .stage_generation_common import (
    ErroneousGenerationInput,
    count_existing_stage_matches,
    get_generation_block_reason,
)
from .stage_generation_form_context import (
    GenerationFormInput,
    GenerationFormState,
    build_flatout2_generation_form_context,
    build_generation_form_context,
)


def choose_seeding_stage(
    stage_tabs: list[Any], generation_state_by_id: dict[Any, dict]
) -> Any:
    """Return the first stage that can be drawn now, else the first
    one."""
    return next(
        (
            stage
            for stage in stage_tabs
            if _is_drawable(generation_state_by_id.get(stage.id))
        ),
        stage_tabs[0] if stage_tabs else None,
    )


def _is_drawable(state: dict | None) -> bool:
    return (
        state is not None
        and not state.get('block_reason')
        and not state.get('has_matches')
    )


def build_seeding_tab(
    party: Any,
    tournament: Any,
    stage: Any,
    erroneous: ErroneousGenerationInput | None = None,
) -> dict[str, Any]:
    if stage is None:
        return {'stage': None}

    form_input = GenerationFormInput(
        party=party,
        tournament=tournament,
        stage=stage,
        erroneous=erroneous or ErroneousGenerationInput(),
    )
    form_context = _build_form_context(form_input)
    refusal = form_context.get('refusal')
    return {
        'stage': stage,
        'refusal': refusal,
        'can_end_checkin': refusal is not None
        and _can_end_checkin(tournament, stage),
        'form': None if refusal is not None else form_context,
        'preliminary_type': _get_preliminary_type(party, tournament, stage),
        # an empty placeholder bracket has not been drawn
        'is_drawn': count_existing_stage_matches(party, tournament, stage) > 0,
    }


def _get_preliminary_type(party: Any, tournament: Any, stage: Any) -> Any:
    """Return the type of the preliminary round the seeds of a main
    stage of the stage builder follow, if any."""
    preliminary_id = (stage.settings or {}).get('builder_preliminary_stage_id')
    if not preliminary_id:
        return None

    return next(
        (
            item.type
            for item in get_stages_for_tournament(party.id, tournament.id)
            if str(item.id) == str(preliminary_id)
        ),
        None,
    )


def _build_form_context(form_input: GenerationFormInput) -> dict[str, Any]:
    party = form_input.party
    tournament = form_input.tournament
    stage = form_input.stage

    refusal = get_generation_block_reason(party, tournament, stage)
    if refusal is not None:
        return {'refusal': refusal}

    participants_result = get_stage_generation_participants(
        party.id, tournament.id, stage.id
    )
    if participants_result.is_err():
        return {'refusal': participants_result.unwrap_err()}

    participants = participants_result.unwrap()
    match_count = count_existing_stage_matches(party, tournament, stage)
    if is_flatout2_stage_type(stage.type):
        return build_flatout2_generation_form_context(
            form_input,
            participants,
            GenerationFormState(existing_stage_match_count=match_count),
        )

    return build_generation_form_context(
        form_input,
        participants,
        GenerationFormState(
            existing_stage_match_count=match_count,
            is_locked_auto_seeding=is_main_stage_seeding_locked(stage),
        ),
    )


def _can_end_checkin(tournament: Any, stage: Any) -> bool:
    """While the check-in that holds the drawing up is open, it can be
    ended right here."""
    return (
        get_checkin_phase(tournament) == CheckinPhase.open
        and get_checkin_phase(tournament, stage_id=stage.id)
        == CheckinPhase.open
    )
