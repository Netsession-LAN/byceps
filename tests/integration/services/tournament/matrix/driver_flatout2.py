"""
Lifecycle driver: the extra steps of FlatOut 2 stages. A stage by hand
gets its matches assigned like the admin form does; a stage of the
stage builder gets a host per match, round by round.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import math

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.dbmodels import DbTournamentMatch
from byceps.services.tournament.flatout2 import (
    FLATOUT2_TRACK_CHOICES_BY_MODE,
    FLATOUT2_VEHICLE_CHOICES_BY_MODE,
)
from byceps.services.tournament.generation_participants import (
    get_stage_generation_participants,
)
from byceps.services.tournament.match_generation import (
    StageMatchGenerationOptions,
)
from byceps.services.tournament.models import (
    Stage,
    StageType,
    TournamentID,
)
from byceps.services.tournament.stage_generation import (
    build_stage_generation_payload,
)
from byceps.services.tournament.stage_generation_base import (
    distribute_evenly,
)
from byceps.util.result import Err, Ok, Result

from .formats import FLATOUT2_MAX_PLAYERS
from .world import World


RACE = {
    'mode': 'single_race',
    'track': FLATOUT2_TRACK_CHOICES_BY_MODE['single_race'][0],
    'vehicle': FLATOUT2_VEHICLE_CHOICES_BY_MODE['single_race'][0],
}


def is_manual_flatout2_stage(stage: Stage) -> bool:
    settings = stage.settings or {}
    return stage.type == StageType.ffa_flatout2_single_elimination and (
        bool(settings.get('flatout2_manual_stage'))
        or not settings.get('builder_kind')
    )


def flatout2_generation_options(
    party_id: PartyID, tournament_id: TournamentID, stage: Stage
) -> Result[StageMatchGenerationOptions, str]:
    if is_manual_flatout2_stage(stage):
        return _manual_options(party_id, tournament_id, stage)
    return _host_options(party_id, tournament_id, stage)


def next_flatout2_round(world: World, stage: Stage) -> int | None:
    """The next round of a builder FlatOut 2 stage, once the current one
    is complete; `None` if there is none."""
    if (
        stage.type != StageType.ffa_flatout2_single_elimination
        or is_manual_flatout2_stage(stage)
    ):
        return None
    open_count = db.session.scalar(
        select(func.count(DbTournamentMatch.id))
        .filter_by(stage_id=stage.id)
        .filter(DbTournamentMatch.state != 'completed')
    )
    if open_count:
        return None
    payload = build_stage_generation_payload(
        world.party_id,
        world.tournament_id,
        stage.id,
        require_flatout2_hosts=False,
    )
    if payload.is_err() or not payload.unwrap().match_specs:
        return None
    round_no = payload.unwrap().match_specs[0].round_no
    existing = db.session.scalar(
        select(func.count(DbTournamentMatch.id)).filter_by(
            stage_id=stage.id, round_no=round_no
        )
    )
    # A builder round stage holds one round only; once it exists,
    # there is nothing left to generate in this stage.
    return None if existing else round_no


def _manual_options(
    party_id: PartyID, tournament_id: TournamentID, stage: Stage
) -> Result[StageMatchGenerationOptions, str]:
    """All participants, split evenly into matches of at most eight."""
    participants_result = get_stage_generation_participants(
        party_id, tournament_id, stage.id
    )
    if participants_result.is_err():
        return Err(participants_result.unwrap_err())
    ids = [str(participant.id) for participant in participants_result.unwrap()]
    match_count = max(1, math.ceil(len(ids) / FLATOUT2_MAX_PLAYERS))
    blueprints, match_settings, offset = {}, {}, 0
    for match_no, size in enumerate(
        distribute_evenly(len(ids), match_count), start=1
    ):
        match_ids = ids[offset : offset + size]
        offset += size
        blueprints[f'1:{match_no}'] = {
            'participant_ids': match_ids,
            'host_participant_id': match_ids[0] if match_ids else None,
        }
        match_settings[(1, match_no)] = {
            'host_participant_id': match_ids[0] if match_ids else None,
            'flatout2_races': [RACE],
        }
    patch = {
        'flatout2_manual_stage': True,
        'round_count': 1,
        'flatout2_rounds': [
            {'round_no': 1, 'match_count': match_count, 'races': [RACE]}
        ],
        'flatout2_match_blueprints': blueprints,
    }
    return Ok(
        StageMatchGenerationOptions(
            stage_settings_patch=patch,
            match_settings_by_round_and_match_no=match_settings,
        )
    )


def _host_options(
    party_id: PartyID, tournament_id: TournamentID, stage: Stage
) -> Result[StageMatchGenerationOptions, str]:
    """The first participants of the round host its matches."""
    payload_result = build_stage_generation_payload(
        party_id,
        tournament_id,
        stage.id,
        require_flatout2_hosts=False,
    )
    if payload_result.is_err():
        return Err(payload_result.unwrap_err())
    payload = payload_result.unwrap()
    if not payload.match_specs:
        return Err('no FlatOut 2 round to generate')
    round_no = payload.match_specs[0].round_no
    hosts = [
        str(participant.id)
        for participant in payload.participants[: len(payload.match_specs)]
    ]
    hosts_by_round = dict(stage.settings.get('flatout2_round_hosts') or {})
    hosts_by_round[str(round_no)] = hosts
    return Ok(
        StageMatchGenerationOptions(
            stage_settings_patch={'flatout2_round_hosts': hosts_by_round}
        )
    )
