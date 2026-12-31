"""
Lifecycle driver, part 1: create the tournament and its stages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from byceps.database import db
from byceps.services.tournament import (
    coin_service,
    stage_builder_service,
    stage_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    Stage,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_ADMIN_ONLY,
)
from byceps.services.tournament.stage_builder_timing import StageTiming
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .cases import CHECKIN_OFF, COINS_OFF, Case
from .expectations import (
    HAND_TOP_N,
    HAND_TOP_N_PER_GROUP,
    HAND_TOP_N_PER_MATCH,
    participant_limit_for,
)
from .formats import (
    builder_structure,
    FFA_MAX_PLAYERS,
    FLATOUT2_MAX_PLAYERS,
    grand_final_settings,
    is_by_hand_allowed,
    MULTI_SOURCE,
    PER_GROUP,
    PER_MATCH,
    PLANNER,
    PRELIM_MAIN,
    SWISS_THRESHOLD,
)
from .world import World


# The roster lock comes after the registration deadline (user guide,
# "Roster lock": deadline, roster lock, start).
LOCK_AFTER_DEADLINE = timedelta(seconds=10)


COIN_COST = 3
COIN_AMOUNT_PER_TICKET = 10
MATCH_DURATION_MINUTES = 20
BREAK_MINUTES = 5
MAIN_STAGE_NAME = 'Main stage'
TIMING = StageTiming(
    match_duration_minutes=MATCH_DURATION_MINUTES,
    max_matches_per_round=None,
    break_between_rounds_minutes=BREAK_MINUTES,
)


def create_tournament(case: Case, party, admin):
    switches = case.switches
    if switches.coins != COINS_OFF:
        assert coin_service.configure_coin_settings(
            party.id,
            admin,
            enabled=True,
            default_coin_amount=COIN_AMOUNT_PER_TICKET,
            ticket_category_coin_amounts={},
        ).is_ok()
    return tournament_service.create_tournament(
        party.id,
        'matrix-' + generate_token().lower(),
        admin,
        _field_values(case),
    ).unwrap()


def _field_values(case: Case) -> TournamentFieldValues:
    switches = case.switches
    now = datetime.utcnow().replace(microsecond=0)
    with_checkin = switches.checkin != CHECKIN_OFF
    charge_mode, refund_policy = (
        (CoinChargeMode.captain_only, CoinRefundPolicy.until_first_match)
        if switches.coins == COINS_OFF
        else switches.coins
    )
    entry = switches.entry
    deadline = now + timedelta(hours=1) if switches.deadlines_passed else None
    return TournamentFieldValues(
        title='Matrix ' + case.core.id,
        mode=case.core.mode,
        registration_mode=entry.mode,
        registration_deadline=deadline,
        roster_lock_at=deadline + LOCK_AFTER_DEADLINE if deadline else None,
        starts_at=now + timedelta(days=1),
        checkin_open_at=now - timedelta(hours=12) if with_checkin else None,
        checkin_close_at=now + timedelta(hours=12) if with_checkin else None,
        team_size=entry.team_size,
        substitute_count=entry.substitutes,
        participant_limit=participant_limit_for(case.count, case.core),
        coin_cost=0 if switches.coins == COINS_OFF else COIN_COST,
        coin_charge_mode=charge_mode,
        coin_refund_policy=refund_policy,
    )


# --- stages -----------------------------------------------------------


def create_stages(world: World) -> None:
    core = world.case.core
    if core.setup == PLANNER:
        _build_plan(world)
        return

    if core.setup == MULTI_SOURCE:
        sources = [
            _create_stage(world, core.second_prelim, 'Preliminary A', {}),
            _create_stage(
                world,
                core.prelim,
                'Preliminary B',
                grand_final_settings(core.prelim, core.prelim_grand_final),
            ),
        ]
    elif core.setup == PRELIM_MAIN:
        sources = [
            _create_stage(
                world,
                core.prelim,
                'Preliminary',
                grand_final_settings(core.prelim, core.prelim_grand_final),
            )
        ]
    else:
        sources = []

    link = _source_settings(core.source, sources)
    if is_by_hand_allowed(core):
        _create_stage(
            world,
            core.main,
            MAIN_STAGE_NAME,
            link | grand_final_settings(core.main, core.grand_final),
        )
    else:
        _create_existing_follow_up(world, link)


def _create_existing_follow_up(world: World, link: dict) -> None:
    """A pair that can no longer be built: the main stage of a
    tournament from before the pair rule, linked to its sources as it
    was stored then."""
    core = world.case.core
    main = _create_stage(
        world,
        core.main,
        MAIN_STAGE_NAME,
        grand_final_settings(core.main, core.grand_final),
    )
    db_stage = db.session.get(DbTournamentStage, main.id)
    db_stage.settings_json = {**db_stage.settings_json, **link}
    db.session.commit()


def _source_settings(source: str, source_stages: list[Stage]) -> dict:
    if not source_stages:
        return {'participant_source_mode': 'tournament'}
    stage_ids = [str(stage.id) for stage in source_stages]
    if source == PER_MATCH:
        return {
            'participant_source_mode': 'stage_match_qualifiers',
            'qualifier_source_stage_ids': stage_ids,
            'qualifier_top_n_per_match': HAND_TOP_N_PER_MATCH,
        }
    return {
        'participant_source_mode': 'stage_qualifiers',
        'qualifier_source_stage_ids': stage_ids,
        'qualifier_selection_mode': source,
        'qualifier_top_n': (
            HAND_TOP_N_PER_GROUP if source == PER_GROUP else HAND_TOP_N
        ),
    }


def _create_stage(world: World, stage_type, name, settings) -> Stage:
    return stage_service.create_stage(
        world.party_id,
        world.tournament_id,
        stage_service.StageDetails(
            type=stage_type,
            name=name,
            settings=_stage_settings(world, stage_type) | settings,
        ),
        world.env.admin,
    ).unwrap()


def _stage_settings(world: World, stage_type: StageType) -> dict[str, Any]:
    settings: dict[str, Any] = {
        'result_report_mode': world.case.switches.report_mode,
        'match_duration_minutes': MATCH_DURATION_MINUTES,
        'break_between_rounds_minutes': BREAK_MINUTES,
    }
    if stage_type == StageType.single_elimination:
        settings['include_consolation_final'] = world.case.switches.consolation
    if stage_type == StageType.swiss:
        settings['swiss_threshold'] = SWISS_THRESHOLD
    if stage_type == StageType.ffa_flatout2_single_elimination:
        settings['max_players_per_match'] = FLATOUT2_MAX_PLAYERS
    elif world.case.core.mode == TournamentMode.ffa:
        settings['max_players_per_match'] = FFA_MAX_PLAYERS
    return settings


def _build_plan(world: World) -> None:
    core = world.case.core
    result = stage_builder_service.build_stage_builder_plan(
        world.party_id,
        world.tournament_id,
        builder_structure(core),
        TIMING,
        world.env.admin,
    )
    if result.is_err():
        world.note_error('stage builder', result.unwrap_err())
        return
    for stage in tournament_queries.get_stages_for_tournament(
        world.party_id, world.tournament_id
    ):
        _adjust_builder_stage(world, stage)


def _adjust_builder_stage(world: World, stage: Stage) -> None:
    """As an admin does after the builder: set the result mode of the
    tournament's choice (the builder's admin-only Swiss preliminary and
    the FFA stages stay as they are) and the match for third place."""
    switches = world.case.switches
    changes: dict[str, Any] = {}
    if stage.settings.get('result_report_mode') != (
        RESULT_REPORT_MODE_ADMIN_ONLY
    ):
        changes['result_report_mode'] = switches.report_mode
    if stage.type == StageType.single_elimination and not switches.consolation:
        changes['include_consolation_final'] = False
    if not changes:
        return
    result = stage_service.update_stage(
        world.party_id,
        world.tournament_id,
        stage.id,
        stage_service.StageDetails(
            type=stage.type, name=stage.name, settings=changes
        ),
        world.env.admin,
    )
    if result.is_err():
        world.note_error(f'adjust stage {stage.name}', result.unwrap_err())
