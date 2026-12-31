"""
A field larger than a main stage of the stage builder (eight) for the
stage level of the state tables: solo tournaments with players added by the admin
(with tickets), and playing them by admin results (slot 1 wins; the
slots of a free-for-all match finish in their order).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import update

from byceps.database import db
from byceps.services.ticketing import ticket_creation_service
from byceps.services.tournament import (
    match_queries,
    participant_admin_addition,
    result_service,
    stage_service,
    tournament_lifecycle_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.blueprints.admin.result_form_ffa import (
    build_ffa_score_and_ranking,
)
from byceps.services.tournament.blueprints.admin.result_form_helpers import (
    build_flatout2_score_and_ranking,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import (
    RegistrationMode,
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

from .permission_world import SiteWorld
from .state_world import OPEN_MATCH_STATES, enter_admin_result


FIELD = 12
SMALL_FIELD = 10
MAIN_SIZE = 8
FFA_PLAYERS_PER_MATCH = 4
FLATOUT2_PLAYERS_PER_MATCH = 8
TOP_N_PER_MATCH = 2
MAX_ROUNDS = 12
FFA_TYPES = frozenset(
    {
        StageType.ffa_simple,
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    }
)
NO_TIMING = StageTiming(
    match_duration_minutes=None,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)


# --- the field ---------------------------------------------------------------------


def field_tournament(env, mode: TournamentMode):
    return tournament_service.create_tournament(
        env.site_party.id,
        'stage-' + generate_token(8).lower(),
        env.cast.admin,
        TournamentFieldValues(
            title='Stage ' + generate_token(6),
            mode=mode,
            registration_mode=RegistrationMode.solo,
            starts_at=datetime.utcnow() + timedelta(hours=4),
        ),
    ).unwrap()


def add_field(env, makers, tournament, count: int) -> None:
    make_user, make_ticket_category = makers
    party = env.site_party
    category = make_ticket_category(party.id, 'Field-' + generate_token())
    for _ in range(count):
        user = make_user('F_' + generate_token(8))
        ticket_creation_service.create_ticket(category, user, user=user)
        participant_admin_addition.add_user_participant_by_admin(
            party.id, tournament.id, user, env.cast.admin
        ).unwrap()


def field_world(env, tournament) -> SiteWorld:
    # The solo slot of a site world holds the tournament.
    return SiteWorld(party=env.site_party, solo=tournament, team=tournament)


def publish(env, tournament) -> None:
    tournament_lifecycle_service.publish_tournament(
        env.site_party.id, tournament.id, env.cast.admin
    ).unwrap()


# --- playing ----------------------------------------------------------------------


def play_all_but(env, tournament, waiting) -> None:
    """Enter an admin result for every open match of the tournament
    outside the waiting stage, round by round (slot 1 wins; the slots
    of a free-for-all match finish in their order)."""
    stages = {
        stage.id: stage
        for stage in tournament_queries.get_stages_for_tournament(
            env.site_party.id, tournament.id
        )
    }
    for _ in range(MAX_ROUNDS):
        matches = _open_matches(env, tournament, waiting.id)
        if not matches:
            return
        for match in matches:
            _report(env, tournament, stages[match.stage_id], match)
    raise AssertionError('matches still open')


def _open_matches(env, tournament, waiting_stage_id) -> list:
    db.session.expire_all()
    matches = match_queries.get_matches_for_tournament(
        env.site_party.id, tournament.id
    )
    return [
        match
        for match in matches
        if match.stage_id != waiting_stage_id
        and match.state in OPEN_MATCH_STATES
    ]


def _report(env, tournament, stage, match) -> None:
    if stage.type not in FFA_TYPES:
        enter_admin_result(env.site_party, tournament, match, env.cast.admin)
        return
    slots = sorted(
        match_queries.get_match_slots_for_match(match.id),
        key=lambda slot: slot.slot_no,
    )
    slot_nos = [slot.slot_no for slot in slots if slot.participant_id]
    score, ranking = _ffa_score(stage, slot_nos)
    result_service.report_result(
        env.site_party.id,
        tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=env.cast.admin.id,
            idempotency_key='f-' + generate_token(),
            winner_slot=slot_nos[0],
            score=score,
            ranking=ranking,
            actor_is_admin_or_referee=True,
            admin_comment='Decision of the tournament staff',
        ),
    ).unwrap()


def _ffa_score(stage, slot_nos: list[int]):
    if stage.type == StageType.ffa_flatout2_single_elimination:
        points = {
            slot_no: 10 * (len(slot_nos) - index)
            for index, slot_no in enumerate(slot_nos)
        }
        return build_flatout2_score_and_ranking(points)
    placements = {slot_no: index + 1 for index, slot_no in enumerate(slot_nos)}
    return build_ffa_score_and_ranking(
        placements,
        dict.fromkeys(slot_nos, 0),
        (stage.settings or {}).get('placement_points'),
    )


def ffa_stage(env, tournament, settings: dict):
    return stage_service.create_stage(
        env.site_party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.ffa_single_elimination,
            name='Heats ' + generate_token(4),
            settings={
                'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY,
                'max_players_per_match': FFA_PLAYERS_PER_MATCH,
            }
            | settings,
        ),
        env.cast.admin,
    ).unwrap()


def write_settings(stage_id, settings: dict) -> None:
    db.session.execute(
        update(DbTournamentStage)
        .filter_by(id=stage_id)
        .values(settings_json=settings)
    )
    db.session.commit()
