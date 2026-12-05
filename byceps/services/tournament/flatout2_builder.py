"""
byceps.services.tournament.flatout2_builder
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

FlatOut 2: round stages of the stage builder and match generation.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import math
from typing import Any

from flask_babel import gettext

from byceps.database import db
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentStage,
)
from .flatout2_builder_payload import (
    build_flatout2_stage_generation_payload as build_flatout2_stage_generation_payload,
    build_manual_flatout2_stage_generation_payload as build_manual_flatout2_stage_generation_payload,
)
from .gen_flatout2_builder_parts import (
    build_flatout2_builder_round_stage_settings,
    create_flatout2_builder_container_stage,
    Flatout2BuilderContainer,
    Flatout2BuilderRound,
    Flatout2InitialRoundSource,
)
from .models import (
    StageID,
)
from .stage_generation_base import (
    distribute_evenly,
)


def summarize_flatout2_builder_rounds(
    *,
    participant_count: int,
    max_players_per_match: int,
    stop_when_participants_at_most: int | None,
) -> list[dict[str, int]]:
    if participant_count < 2 or max_players_per_match < 2:
        return []

    qualifier_count_per_match = 3
    round_summaries: list[dict[str, int]] = []
    current_participant_count = participant_count
    round_no = 1

    while current_participant_count > 1:
        match_count = math.ceil(
            current_participant_count / max_players_per_match
        )
        if match_count < 1:
            break

        round_summaries.append(
            _build_flatout2_builder_round_summary(
                round_no, current_participant_count, match_count
            )
        )

        qualified_participant_count = match_count * qualifier_count_per_match
        if _is_last_flatout2_builder_round(
            match_count,
            qualified_participant_count,
            stop_when_participants_at_most,
        ):
            break

        if qualified_participant_count >= current_participant_count:
            # The field does not shrink (at most 5 players per match, 3
            # qualify each); another round would loop forever.
            break

        current_participant_count = qualified_participant_count
        round_no += 1

    return round_summaries


def _build_flatout2_builder_round_summary(
    round_no: int, participant_count: int, match_count: int
) -> dict[str, int]:
    heat_sizes = distribute_evenly(participant_count, match_count)
    max_heat_size = max(heat_sizes) if heat_sizes else 0
    return {
        'round_no': round_no,
        'match_count': match_count,
        'max_heat_size': max_heat_size,
    }


def _is_last_flatout2_builder_round(
    match_count: int,
    qualified_participant_count: int,
    stop_when_participants_at_most: int | None,
) -> bool:
    if match_count == 1:
        return True

    return (
        stop_when_participants_at_most is not None
        and qualified_participant_count <= stop_when_participants_at_most
    )


def _build_flatout2_round_stage_display_title(
    round_no: int, total_round_count: int, role: str
) -> str:
    if role == 'preliminary':
        return gettext('Preliminary round %(round_no)s', round_no=round_no)

    if total_round_count > 0 and round_no == total_round_count:
        return gettext('Final')

    return gettext('Round %(round_no)s', round_no=round_no)


def create_flatout2_builder_round_stages(
    container: Flatout2BuilderContainer,
    round_summaries: list[dict[str, int]],
    initial_source: Flatout2InitialRoundSource,
) -> tuple[DbTournamentStage, list[DbTournamentStage]]:
    container_settings, container_stage = (
        create_flatout2_builder_container_stage(container)
    )

    created_round_stages: list[DbTournamentStage] = []
    previous_stage_id: StageID | None = None
    total_round_count = len(round_summaries)

    for index, round_summary in enumerate(round_summaries, start=1):
        builder_round = _build_flatout2_builder_round(
            index, round_summary, total_round_count, container.role
        )
        round_settings = build_flatout2_builder_round_stage_settings(
            container,
            container_stage.id,
            builder_round,
            previous_stage_id,
            initial_source,
        )
        db_round_stage = _add_flatout2_builder_round_stage(
            container, index, builder_round.display_title, round_settings
        )
        created_round_stages.append(db_round_stage)
        previous_stage_id = db_round_stage.id

    container_settings['builder_materialized_stage_ids'] = [
        str(db_stage.id) for db_stage in created_round_stages
    ]
    container_settings['builder_materialized_stage_count'] = len(
        created_round_stages
    )
    container_stage.settings_json = container_settings

    return container_stage, created_round_stages


def _build_flatout2_builder_round(
    index: int,
    round_summary: dict[str, int],
    total_round_count: int,
    role: str,
) -> Flatout2BuilderRound:
    round_no = int(round_summary.get('round_no') or index)
    return Flatout2BuilderRound(
        round_no=round_no,
        display_title=_build_flatout2_round_stage_display_title(
            round_no, total_round_count, role
        ),
        is_final=round_no == total_round_count,
        summary=round_summary,
    )


def _add_flatout2_builder_round_stage(
    container: Flatout2BuilderContainer,
    index: int,
    stage_name: str,
    round_settings: dict[str, Any],
) -> DbTournamentStage:
    db_round_stage = DbTournamentStage(
        StageID(generate_uuid7()),
        container.tournament_id,
        container.order_no_start + index,
        container.stage_type,
        stage_name,
        container.now,
        settings_json=round_settings,
    )
    db.session.add(db_round_stage)
    return db_round_stage
