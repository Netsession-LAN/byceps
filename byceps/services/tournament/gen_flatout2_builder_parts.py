"""
byceps.services.tournament.gen_flatout2_builder_parts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

FlatOut 2 builder helpers: container and round stage settings of the
stage builder, and match specs of a manually prepared FlatOut 2 stage.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from flask_babel import gettext

from byceps.database import db
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentStage,
)
from .engines.base import MatchSpec, SlotSpec
from .gen_flatout2_builder_parts_ids import (
    _parse_manual_flatout2_match_participant_ids,
)
from .models import (
    ParticipantID,
    StageID,
    StageType,
    TournamentID,
)
from .result_report_mode import (
    RESULT_REPORT_MODE_ADMIN_ONLY,
)


@dataclass(frozen=True, kw_only=True)
class Flatout2InitialRoundSource:
    """Where the participants of the first round stage come from."""

    source_mode: str
    source_stage_ids: list[StageID] | None
    qualifier_top_n: int | None
    qualifier_top_n_per_match: int | None


@dataclass(frozen=True, kw_only=True)
class Flatout2BuilderContainer:
    """The container stage that groups the round stages of the builder."""

    tournament_id: TournamentID
    order_no_start: int
    container_name: str
    role: str
    stage_type: StageType
    common_settings: dict[str, Any]
    now: datetime


@dataclass(frozen=True, kw_only=True)
class Flatout2BuilderRound:
    """One round stage of the builder."""

    round_no: int
    display_title: str
    is_final: bool
    summary: dict[str, int]


def create_flatout2_builder_container_stage(
    container: Flatout2BuilderContainer,
) -> tuple[dict[str, Any], DbTournamentStage]:
    container_settings = dict(container.common_settings)
    container_settings.update(
        {
            'builder_role': container.role,
            'builder_is_container': True,
            'builder_materialized_stage_ids': [],
        }
    )
    container_stage = DbTournamentStage(
        StageID(generate_uuid7()),
        container.tournament_id,
        container.order_no_start,
        container.stage_type,
        container.container_name,
        container.now,
        settings_json=container_settings,
    )
    db.session.add(container_stage)
    return container_settings, container_stage


def build_flatout2_builder_round_stage_settings(
    container: Flatout2BuilderContainer,
    container_stage_id: StageID,
    builder_round: Flatout2BuilderRound,
    previous_stage_id: StageID | None,
    initial_source: Flatout2InitialRoundSource,
) -> dict[str, Any]:
    round_settings = dict(container.common_settings)
    round_settings.update(
        {
            'builder_role': f'{container.role}_round',
            'builder_parent_stage_id': str(container_stage_id),
            'builder_materialized_round_stage': True,
            'builder_display_round_no': builder_round.round_no,
            'builder_display_title': builder_round.display_title,
            'builder_round_is_final': builder_round.is_final,
            'builder_expected_match_count': builder_round.summary.get(
                'match_count'
            ),
            'builder_expected_max_heat_size': builder_round.summary.get(
                'max_heat_size'
            ),
            'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY,
        }
    )

    if previous_stage_id is None:
        round_settings.update(_initial_round_source_settings(initial_source))
    else:
        round_settings['participant_source_mode'] = 'stage_match_qualifiers'
        round_settings['qualifier_source_stage_ids'] = [str(previous_stage_id)]
        round_settings['qualifier_top_n_per_match'] = 3

    return round_settings


def _initial_round_source_settings(
    initial_source: Flatout2InitialRoundSource,
) -> dict[str, Any]:
    settings: dict[str, Any] = {
        'participant_source_mode': initial_source.source_mode
    }
    if initial_source.source_mode in {
        'stage_qualifiers',
        'stage_match_qualifiers',
    }:
        settings['qualifier_source_stage_ids'] = [
            str(stage_id)
            for stage_id in (initial_source.source_stage_ids or [])
        ]
    if initial_source.qualifier_top_n is not None:
        settings['qualifier_top_n'] = initial_source.qualifier_top_n
    if initial_source.qualifier_top_n_per_match is not None:
        settings['qualifier_top_n_per_match'] = (
            initial_source.qualifier_top_n_per_match
        )
    return settings


def read_manual_flatout2_max_players_per_match(
    settings: dict[str, Any],
) -> Result[int, str]:
    try:
        max_players_per_match = int(settings.get('max_players_per_match') or 8)
    except TypeError, ValueError:
        return Err(
            gettext(
                'The maximum number of participants per FlatOut 2 match is invalid.'
            )
        )

    if max_players_per_match < 2 or max_players_per_match > 8:
        return Err(
            gettext(
                'FlatOut 2 only supports between 2 and 8 participants per match.'
            )
        )

    return Ok(max_players_per_match)


@dataclass(frozen=True, kw_only=True)
class ManualFlatout2MatchSpecs:
    """The match specs of a manually prepared FlatOut 2 stage, collected
    round by round."""

    raw_match_blueprints: dict[str, Any]
    max_players_per_match: int
    match_specs: list[MatchSpec]
    seen_match_nos: set[int] = field(default_factory=set)


def append_manual_flatout2_round_match_specs(
    raw_round: dict[str, Any], collected: ManualFlatout2MatchSpecs
) -> str | None:
    """Append the match specs of one round; return an error message, if any."""
    round_result = _parse_manual_flatout2_round(raw_round)
    if round_result.is_err():
        return round_result.unwrap_err()
    round_no, match_count = round_result.unwrap()

    for match_index in range(1, match_count + 1):
        error = _append_manual_flatout2_match_spec(
            round_no, match_index, collected
        )
        if error is not None:
            return error

    return None


def _parse_manual_flatout2_round(
    raw_round: dict[str, Any],
) -> Result[tuple[int, int], str]:
    """Return round number and match count of a round configuration."""
    try:
        round_no = int(raw_round.get('round_no') or 0)
        match_count = int(raw_round.get('match_count') or 0)
    except TypeError, ValueError:
        return Err(gettext('The FlatOut 2 round configuration is invalid.'))

    if round_no < 1 or match_count < 1:
        return Err(gettext('Each FlatOut 2 round requires at least one match.'))

    return Ok((round_no, match_count))


def _append_manual_flatout2_match_spec(
    round_no: int, match_index: int, collected: ManualFlatout2MatchSpecs
) -> str | None:
    """Append the spec of the round's n-th match; return an error message,
    if any."""
    match_no = len(collected.match_specs) + 1
    if match_no in collected.seen_match_nos:
        return gettext('The FlatOut 2 match numbers are not unique.')
    collected.seen_match_nos.add(match_no)

    match_key = f'{round_no}:{match_index}'
    blueprint = collected.raw_match_blueprints.get(match_key)
    if not isinstance(blueprint, dict):
        blueprint = {}

    participant_ids_result = _parse_manual_flatout2_match_participant_ids(
        blueprint, collected.max_players_per_match
    )
    if participant_ids_result.is_err():
        return participant_ids_result.unwrap_err()
    participant_ids = participant_ids_result.unwrap()

    collected.match_specs.append(
        _build_manual_flatout2_match_spec(round_no, match_no, participant_ids)
    )
    return None


def _build_manual_flatout2_match_spec(
    round_no: int,
    match_no: int,
    participant_ids: list[ParticipantID | None],
) -> MatchSpec:
    real_participant_ids = [
        participant_id
        for participant_id in participant_ids
        if participant_id is not None
    ]

    slots = [
        SlotSpec(
            slot_no=slot_no,
            participant_id=participant_id,
            source_match_no=None,
        )
        for slot_no, participant_id in enumerate(participant_ids, start=1)
    ]

    return MatchSpec(
        round_no=round_no,
        match_no=match_no,
        state='ready' if len(real_participant_ids) >= 2 else 'pending',
        slots=slots,
    )
