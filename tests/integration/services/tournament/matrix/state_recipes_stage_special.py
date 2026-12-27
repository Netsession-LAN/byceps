"""
The preconditions of drawing and resetting a stage (state tables, stage
level) in the team tournament of a permission world while playing
(teams `A`, `X`, `F`, `Y`; stage 1 drawn): too few participants, a
source stage not completed or too small, qualifiers from two sources,
a following stage already drawn, a tournament that is over, and a
Swiss stage played to its end. The stage builder cases follow in
`state_recipes_stage_builder.py`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import delete, select

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    participant_admin_service,
    stage_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentStage,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    ParticipantDisqualification,
    StageType,
)
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_ADMIN_ONLY,
)
from byceps.services.tournament.stage_reset import reset_stage

from .state_recipes_stage import generate_by_form, post_stage, stage_ids
from .state_recipes_stage_builder import BUILDER_CASES
from .state_requests import Observation, observe_call
from .state_world import as_draft, build_situation, complete_all_matches


SWISS_THRESHOLD = 2
OPEN_STATES = frozenset({'pending', 'ready', 'pending_confirmation'})


def observe_special(env, makers, row: dict) -> Observation:
    variant = row['variant']
    if variant in BUILDER_CASES:
        return BUILDER_CASES[variant](env, makers, row)
    return _CASES[variant](env, row)


# --- building blocks --------------------------------------------------------------


def _playing(env):
    world = build_situation(env.site_party, env.cast, 'live_playing')
    return world, stage_ids(world.party, world.team)[0]


def _follow_up_stage(env, world, sources: list, top_n: int):
    """A single elimination stage that takes the best of single
    elimination stages: a pair that can no longer be built, so the link
    is stored as in a tournament from before the pair rule."""
    with as_draft(world.team):
        stage = stage_service.create_stage(
            world.party.id,
            world.team.id,
            stage_service.StageDetails(
                type=StageType.single_elimination,
                name='Follow-up stage',
                settings={'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY},
            ),
            env.cast.admin,
        ).unwrap()
    db_stage = db.session.get(DbTournamentStage, stage.id)
    db_stage.settings_json = {
        **db_stage.settings_json,
        'participant_source_mode': 'stage_qualifiers',
        'qualifier_source_stage_ids': [str(s) for s in sources],
        'qualifier_top_n': top_n,
    }
    db.session.commit()
    return stage


def _second_stage_from_field(env, world, stage_type, settings: dict):
    with as_draft(world.team):
        return stage_service.create_stage(
            world.party.id,
            world.team.id,
            stage_service.StageDetails(
                type=stage_type,
                name='Second stage',
                settings={'result_report_mode': RESULT_REPORT_MODE_ADMIN_ONLY}
                | settings,
            ),
            env.cast.admin,
        ).unwrap()


def _generate(env, world, stage_id) -> None:
    match_generation.generate_stage_matches(
        world.party.id, world.team.id, stage_id, env.cast.admin
    ).unwrap()


def _reset(env, world, stage_id) -> None:
    reset_stage(
        world.party.id, world.team.id, stage_id, env.cast.admin
    ).unwrap()


# --- the cases --------------------------------------------------------------------


def _too_few_participants(env, row) -> Observation:
    world, stage_id = _playing(env)
    _reset(env, world, stage_id)
    for key in ('X', 'F', 'Y'):
        participant_admin_service.disqualify_participant(
            world.party.id,
            world.team.id,
            world.participant_ids[key],
            env.cast.admin,
            ParticipantDisqualification(
                reason_code='rules_violation', comment='Left the field'
            ),
        ).unwrap()
    return generate_by_form(env, world, stage_id)


def _source_not_completed(env, row) -> Observation:
    world, stage_id = _playing(env)
    follow_up = _follow_up_stage(env, world, [stage_id], 2)
    return generate_by_form(env, world, follow_up.id)


def _team_size_invalid(env, row) -> Observation:
    """Team `Y` is ready, but its member is gone (written directly: no
    service lets a ready team fall below its size unnoticed)."""
    world, stage_id = _playing(env)
    _reset(env, world, stage_id)
    db.session.execute(
        delete(DbTournamentTeamMember).filter_by(
            participant_id=world.participant_ids['Y'],
            user_id=env.cast.players['y2'].id,
        )
    )
    db.session.commit()
    return generate_by_form(env, world, stage_id)


def _too_few_qualifiers(env, row) -> Observation:
    world, stage_id = _playing(env)
    complete_all_matches(world.party, world.team, env.cast.admin)
    follow_up = _follow_up_stage(env, world, [stage_id], 8)
    return generate_by_form(env, world, follow_up.id)


def _duplicate_qualifiers(env, row) -> Observation:
    world, stage_id = _playing(env)
    second = _second_stage_from_field(
        env, world, StageType.single_elimination, {}
    )
    _generate(env, world, second.id)
    complete_all_matches(world.party, world.team, env.cast.admin)
    third = _follow_up_stage(env, world, [stage_id, second.id], 2)
    return generate_by_form(env, world, third.id)


def _follow_up_drawn(env, row) -> Observation:
    world, stage_id = _playing(env)
    complete_all_matches(world.party, world.team, env.cast.admin)
    follow_up = _follow_up_stage(env, world, [stage_id], 2)
    _generate(env, world, follow_up.id)
    return post_stage(env, world, stage_id, '/reset')


def _tournament_over(env, row) -> Observation:
    world = build_situation(env.site_party, env.cast, 'closed')
    stage_id = stage_ids(world.party, world.team)[0]
    return post_stage(env, world, stage_id, '/reset')


def _swiss_to_the_end(env, row) -> Observation:
    """Four teams in a Swiss stage; the results of every round, the last
    one included, end the stage without an empty match left over."""
    world, stage_id = _playing(env)
    _reset(env, world, stage_id)
    swiss = _second_stage_from_field(
        env, world, StageType.swiss, {'swiss_threshold': SWISS_THRESHOLD}
    )
    _generate(env, world, swiss.id)

    def play():
        complete_all_matches(world.party, world.team, env.cast.admin)

    return observe_call(world, play, lambda world: _ended(swiss.id))


def _ended(stage_id) -> bool:
    """Every match of the stage is decided; none is left open, and none
    is a shell without participants."""
    db.session.expire_all()
    matches = db.session.scalars(
        select(DbTournamentMatch).filter_by(stage_id=stage_id)
    ).all()
    with_slots = set(
        db.session.scalars(
            select(DbTournamentMatchSlot.match_id).filter(
                DbTournamentMatchSlot.match_id.in_([m.id for m in matches]),
                DbTournamentMatchSlot.participant_id.is_not(None),
            )
        )
    )
    return bool(matches) and all(
        m.state not in OPEN_STATES and m.id in with_slots for m in matches
    )


_CASES = {
    'fewer than 2 participants': _too_few_participants,
    'source stage not completed': _source_not_completed,
    'team without a valid size in the field': _team_size_invalid,
    'source has fewer participants than top N asks for': _too_few_qualifiers,
    'qualified twice from several sources': _duplicate_qualifiers,
    'follow-up stage has already taken over qualifiers': _follow_up_drawn,
    'tournament closed or canceled': _tournament_over,
    'Swiss with 2-4 participants, last round': _swiss_to_the_end,
}
