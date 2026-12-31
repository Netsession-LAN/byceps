"""
Lifecycle driver, part 3: generate the stages in order (by hand, or
wait for the stage builder to do it) and play every match.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    match_queries,
    tournament_lifecycle_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
    DbTournamentStage,
)
from byceps.services.tournament.generation_participants import (
    is_builder_preliminary_skipped,
)
from byceps.services.tournament.models import MatchState, Stage, StageType
from byceps.services.tournament.stage_builder_settings import (
    is_stage_builder_v1_main_stage,
    is_stage_builder_v1_preliminary_stage,
)
from byceps.services.tournament.stage_service import (
    is_stage_fully_completed,
    parse_source_stage_ids,
)

from .cases import AGREE, WITHDRAWN_BEFORE_START
from .driver_dropout import apply_dropout, dropped_ids, is_dropped
from .driver_flatout2 import flatout2_generation_options, next_flatout2_round
from .driver_qualifiers import (
    lower_top_n_to_sources,
    note_qualifier_overlap,
    QUALIFIER_OVERLAP,
)
from .driver_results import (
    course_applies,
    decide_alone,
    MatchContext,
    play,
    play_around,
)
from .expectations import builder_preliminary_impossible
from .formats import SWISS_THRESHOLD
from .world import World, drawn_by_hand


MAX_STEPS = 400
TOO_FEW_QUALIFIED = 'Too few qualified participants for this stage.'
OPEN_STATES = {
    MatchState.ready.value,
    MatchState.pending_confirmation.value,
    MatchState.needs_admin_review.value,
    MatchState.disputed.value,
}


def play_tournament(world: World) -> None:
    failed: set = set()
    # One step plays one match or generates one stage; a league of n
    # entrants has n(n-1)/2 matches.
    count = world.case.count
    for _ in range(max(MAX_STEPS, 8 * count, count * count)):
        world.observe()
        if world.canceled_on_purpose:
            return
        if apply_dropout(world):
            continue
        if _generate_next_stage(world, failed):
            continue
        if _play_open_matches(world, failed):
            continue
        return
    world.note_error('course', 'did not settle')


def close(world: World) -> None:
    if world.canceled_on_purpose:
        return
    result = tournament_lifecycle_service.close_tournament(
        world.party_id, world.tournament_id, world.env.admin
    )
    world.observe()
    if result.is_err():
        world.note_error('close', result.unwrap_err())
        return
    world.statuses_seen.append('closed')


def _stages(world: World) -> list[Stage]:
    db.session.expire_all()
    return tournament_queries.get_stages_for_tournament(
        world.party_id, world.tournament_id
    )


# --- generation -------------------------------------------------------


def _generate_next_stage(world: World, failed: set) -> bool:
    for stage in _stages(world):
        if stage.id in failed or not _wants_generation(world, stage):
            continue
        _generate(world, stage, failed)
        return True
    return False


def _wants_generation(world: World, stage: Stage) -> bool:
    settings = stage.settings or {}
    if settings.get('builder_materialized_stage_ids') or settings.get(
        'builder_materialized_group_stage_ids'
    ):
        return False  # container of generated stages
    if _is_touched(stage):
        return next_flatout2_round(world, stage) is not None
    if is_stage_builder_v1_preliminary_stage(stage):
        main = _builder_main(world)
        return main is not None and not is_builder_preliminary_skipped(main)
    if not _sources_complete(world, stage):
        return False
    if _waits_for_builder(stage) and not is_builder_preliminary_skipped(stage):
        world.note_error(
            stage.name, 'not generated automatically after its sources'
        )
    return True


def _waits_for_builder(stage: Stage) -> bool:
    settings = stage.settings or {}
    return (
        is_stage_builder_v1_main_stage(stage)
        and bool(settings.get('builder_preliminary_stage_id'))
        and settings.get('participant_source_mode') == 'stage_qualifiers'
    )


def _sources_complete(world: World, stage: Stage) -> bool:
    settings = stage.settings or {}
    if settings.get('participant_source_mode', 'tournament') == 'tournament':
        return True
    if is_builder_preliminary_skipped(stage):
        return True
    source_ids = parse_source_stage_ids(
        settings.get('qualifier_source_stage_ids', [])
    )
    return bool(source_ids) and all(
        is_stage_fully_completed(world.tournament_id, source_id)
        for source_id in source_ids
    )


def _builder_main(world: World) -> Stage | None:
    return next(
        (s for s in _stages(world) if is_stage_builder_v1_main_stage(s)),
        None,
    )


def _is_touched(stage: Stage) -> bool:
    assigned = db.session.scalar(
        select(func.count(DbTournamentMatchSlot.id))
        .join(DbTournamentMatch)
        .filter(DbTournamentMatch.stage_id == stage.id)
        .filter(DbTournamentMatchSlot.participant_id.is_not(None))
    )
    results = db.session.scalar(
        select(func.count(DbTournamentMatchResult.id))
        .join(DbTournamentMatch)
        .filter(DbTournamentMatch.stage_id == stage.id)
    )
    return bool(assigned or results)


def _generate(world: World, stage: Stage, failed: set) -> None:
    options = None
    if stage.type == StageType.ffa_flatout2_single_elimination:
        options_result = flatout2_generation_options(
            world.party_id, world.tournament_id, stage
        )
        if options_result.is_err():
            message = options_result.unwrap_err()
            if lower_top_n_to_sources(world, stage, message):
                return  # retried with the next step
            if not _left_too_few(world, stage, message):
                world.note_error(stage.name, message)
            failed.add(stage.id)
            return
        options = options_result.unwrap()
    counts_before = _structure_counts(world)
    note_qualifier_overlap(world, stage)
    try:
        result = match_generation.generate_stage_matches(
            world.party_id,
            world.tournament_id,
            stage.id,
            world.env.admin,
            options,
        )
    except OperationalError as error:
        # The database refused a query (see `league-query-limit`);
        # recorded like a refusal.
        db.session.rollback()
        failed.add(stage.id)
        world.note_error(f'generate {stage.name}', f'database: {error.orig}')
        return
    if result.is_ok():
        world.facts.add(drawn_by_hand(stage.id))
        return
    if lower_top_n_to_sources(world, stage, result.unwrap_err()):
        return  # retried with the next step
    failed.add(stage.id)
    _handle_generation_error(world, stage, result.unwrap_err(), counts_before)


def _handle_generation_error(world, stage, message, counts_before) -> None:
    if _structure_counts(world) != counts_before:
        world.note_error(stage.name, 'failed generation left stages/matches')
    if _is_refusal_by_decision(world, stage, message):
        world.expected_errors.append(f'{stage.name}: {message}')
        _cancel(world)
        return
    if _left_too_few(world, stage, message):
        return
    world.note_error(f'generate {stage.name}', message)


def _left_too_few(world: World, stage: Stage, message: str) -> bool:
    """A qualifier who dropped out leaves a free place, nobody moves up
    (byes instead of substitutes); with fewer than two left, the
    stage is not played."""
    if not (dropped_ids(world) and TOO_FEW_QUALIFIED in message):
        return False
    world.expected_errors.append(f'{stage.name}: {message}')
    return True


def _is_refusal_by_decision(world: World, stage: Stage, message: str) -> bool:
    """Generation has to fail cleanly, and the admin cancels: too few
    participants for the group preliminary of the stage builder; fewer
    participants left than the Swiss threshold (formats.rst: "at least
    as many participants as the threshold"); a participant who qualifies
    from two sources (abort with the names instead of a silent merge)."""
    case = world.case
    if is_stage_builder_v1_preliminary_stage(
        stage
    ) and builder_preliminary_impossible(case.core, case.playing_count):
        return True
    if (
        stage.type == StageType.swiss
        and _takes_the_field(stage)
        and _field_left(world) < SWISS_THRESHOLD
    ):
        return True
    return QUALIFIER_OVERLAP in world.facts and (
        'qualified more than once' in message
    )


def _field_left(world: World) -> int:
    """The entrants playing when the first stage got generated, less
    those who dropped out since (a later stage over the whole field
    gets only who is left)."""
    left_since = {
        entrant.participant_id
        for entrant in world.entrants
        if entrant.dropout not in {None, WITHDRAWN_BEFORE_START}
    }
    return world.case.playing_count - len(left_since)


def _takes_the_field(stage: Stage) -> bool:
    settings = stage.settings or {}
    return settings.get('participant_source_mode', 'tournament') == (
        'tournament'
    )


def _structure_counts(world: World) -> tuple[int, int]:
    db.session.expire_all()
    stages = db.session.scalar(
        select(func.count(DbTournamentStage.id)).filter_by(
            tournament_id=world.tournament_id
        )
    )
    matches = db.session.scalar(
        select(func.count(DbTournamentMatch.id)).filter_by(
            tournament_id=world.tournament_id
        )
    )
    return stages, matches


def _cancel(world: World) -> None:
    result = tournament_lifecycle_service.cancel_tournament(
        world.party_id, world.tournament_id, world.env.admin
    )
    if result.is_err():
        world.note_error('cancel', result.unwrap_err())
        return
    world.statuses_seen.append('canceled')
    world.canceled_on_purpose = True


# --- playing ----------------------------------------------------------


def _play_open_matches(world: World, failed: set) -> bool:
    matches, slots_by_match_id = (
        match_queries.get_matches_and_slots_for_tournament(
            world.party_id, world.tournament_id
        )
    )
    stages_by_id = {stage.id: stage for stage in _stages(world)}
    for match in sorted(matches, key=lambda m: (m.round_no, m.match_no)):
        if match.id in failed or _raw_state(match) not in OPEN_STATES:
            continue
        context = MatchContext(
            world,
            match,
            stages_by_id[match.stage_id],
            slots_by_match_id.get(match.id, []),
        )
        if len(context.slots) < 2 and not _waits_for_the_admin(context):
            continue
        failed.add(match.id)  # every match is played once
        _play_match(world, context)
        return True
    return False


def _waits_for_the_admin(context: MatchContext) -> bool:
    """A duel whose opponent dropped out before it was played goes to
    the admin, who gives the one left the win."""
    return (
        len(context.slots) == 1
        and not context.is_ffa
        and _raw_state(context.match) == MatchState.needs_admin_review.value
    )


def _play_match(world: World, context: MatchContext) -> None:
    course = world.case.switches.course
    if len(context.slots) == 1:
        decide_alone(context)
    elif any(is_dropped(world, s.participant_id) for s in context.slots):
        play_around(context, lambda pid: is_dropped(world, pid))
    elif not world.course_applied and course_applies(context, course):
        world.course_applied = True
        play(context, course)
    else:
        play(context, AGREE)
    world.observe()


def _raw_state(match) -> str:
    return db.session.get(DbTournamentMatch, match.id).state
