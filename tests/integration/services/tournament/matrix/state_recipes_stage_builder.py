"""
The stage level of the state tables with a field larger than a main stage of
the stage builder (eight): solo tournaments with twelve or ten players
(added by the admin, with tickets), set up by the stage builder or by
hand – the main stage without a preliminary, groups that are too
small, the main stage drawn after its preliminary, a FlatOut 2 main
stage after a preliminary, and qualifiers per match from a free-for-all
stage of several rounds.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations


from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    match_queries,
    stage_builder_service,
    tournament_queries,
)
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.stage_service_queries import (
    stage_has_assigned_participants,
)


from .state_recipes_stage import generate_by_form
from .state_recipes_stage_field import (
    FIELD,
    FLATOUT2_PLAYERS_PER_MATCH,
    MAIN_SIZE,
    NO_TIMING,
    SMALL_FIELD,
    TOP_N_PER_MATCH,
    add_field,
    ffa_stage,
    field_tournament,
    field_world,
    play_all_but,
    publish,
    write_settings,
)
from .state_requests import Observation, observe_call


def _plan(env, tournament, structure: StageBuilderStructure) -> dict:
    stage_builder_service.build_stage_builder_plan(
        env.site_party.id, tournament.id, structure, NO_TIMING, env.cast.admin
    ).unwrap()
    stages = tournament_queries.get_stages_for_tournament(
        env.site_party.id, tournament.id
    )
    return {
        (stage.settings or {}).get('builder_role'): stage for stage in stages
    }


def _structure(main: StageType, prelim: StageType | None, **more):
    return StageBuilderStructure(
        main_stage_type=main,
        main_stage_size=MAIN_SIZE,
        preliminary_type=prelim,
        round_robin_builder_mode=(
            'standard' if prelim == StageType.round_robin_groups else None
        ),
        **more,
    )


# --- the cases --------------------------------------------------------------------


def _main_without_preliminary(env, makers, row) -> Observation:
    tournament = field_tournament(env, TournamentMode.duel)
    stages = _plan(
        env, tournament, _structure(StageType.single_elimination, None)
    )
    add_field(env, makers, tournament, FIELD)
    publish(env, tournament)
    world = field_world(env, tournament)
    return generate_by_form(env, world, stages['main'].id)


def _groups_too_small(env, makers, row) -> Observation:
    tournament = field_tournament(env, TournamentMode.duel)
    stages = _plan(
        env,
        tournament,
        _structure(StageType.single_elimination, StageType.round_robin_groups),
    )
    add_field(env, makers, tournament, SMALL_FIELD)
    publish(env, tournament)
    world = field_world(env, tournament)
    return generate_by_form(env, world, stages['preliminary'].id)


def _drawn_after_preliminary(env, makers, row) -> Observation:
    tournament = field_tournament(env, TournamentMode.duel)
    stages = _plan(
        env,
        tournament,
        _structure(StageType.single_elimination, StageType.round_robin_groups),
    )
    return _play_preliminary(env, makers, tournament, stages)


def _flatout2_after_preliminary(env, makers, row) -> Observation:
    """The builder plans a FlatOut 2 main stage without a preliminary;
    the preliminary and its link to the main stage are written
    directly."""
    tournament = field_tournament(env, TournamentMode.ffa)
    stages = _plan(
        env,
        tournament,
        _structure(
            StageType.ffa_flatout2_single_elimination,
            None,
            max_players_per_match=FLATOUT2_PLAYERS_PER_MATCH,
        ),
    )
    preliminary = stages.get('preliminary') or ffa_stage(env, tournament, {})
    main = stages['main']
    write_settings(
        main.id,
        (main.settings or {})
        | {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(preliminary.id)],
            'qualifier_top_n': MAIN_SIZE,
        },
    )
    stages = {'preliminary': preliminary, 'main': main}
    return _play_preliminary(env, makers, tournament, stages)


def _play_preliminary(env, makers, tournament, stages) -> Observation:
    """Play the preliminary to its end: the main stage must be drawn
    then, and not before."""
    add_field(env, makers, tournament, FIELD)
    publish(env, tournament)
    preliminary, main = stages['preliminary'], stages['main']
    match_generation.generate_stage_matches(
        env.site_party.id, tournament.id, preliminary.id, env.cast.admin
    ).unwrap()
    assert not _drawn(tournament, main), 'main stage drawn too early'
    world = field_world(env, tournament)
    return observe_call(
        world,
        lambda: play_all_but(env, tournament, main),
        lambda world: _drawn(tournament, main),
    )


def _drawn(tournament, stage) -> bool:
    db.session.expire_all()
    return stage_has_assigned_participants(tournament.id, stage.id)


def _top_n_per_match(env, makers, row) -> Observation:
    tournament = field_tournament(env, TournamentMode.ffa)
    add_field(env, makers, tournament, FIELD)
    first = ffa_stage(env, tournament, {})
    second = ffa_stage(
        env,
        tournament,
        {
            'participant_source_mode': 'stage_match_qualifiers',
            'qualifier_source_stage_ids': [str(first.id)],
            'qualifier_top_n_per_match': TOP_N_PER_MATCH,
        },
    )
    publish(env, tournament)
    match_generation.generate_stage_matches(
        env.site_party.id, tournament.id, first.id, env.cast.admin
    ).unwrap()
    play_all_but(env, tournament, second)
    world = field_world(env, tournament)
    observation = generate_by_form(env, world, second.id)
    effect = _only_last_round_qualified(env, tournament, first, second)
    return Observation(
        status=observation.status,
        errors=observation.errors,
        changed=observation.changed,
        effect=effect,
    )


def _only_last_round_qualified(env, tournament, first, second) -> bool:
    """The second stage holds the best of each match of the last round
    of the first stage, each once."""
    matches = match_queries.get_matches_for_tournament(
        env.site_party.id, tournament.id
    )
    first_matches = [m for m in matches if m.stage_id == first.id]
    last_round = max(m.round_no for m in first_matches)
    finals = [m for m in first_matches if m.round_no == last_round]
    slots = match_queries.get_match_slots(
        {m.id for m in matches if m.stage_id == second.id}
    )
    entered = [
        slot.participant_id
        for match_slots in slots.values()
        for slot in match_slots
        if slot.participant_id is not None
    ]
    unique = len(entered) == len(set(entered))
    return unique and len(entered) == TOP_N_PER_MATCH * len(finals)


BUILDER_CASES = {
    'main stage, field > main stage size, no preliminary': (
        _main_without_preliminary
    ),
    'group preliminary with groups too small (e.g. 9-11 for a main field of 8)': (
        _groups_too_small
    ),
    'main stage, all source stages completed': _drawn_after_preliminary,
    'main stage FlatOut 2 after a preliminary': _flatout2_after_preliminary,
    'top N per match from a multi-round FFA preliminary': _top_n_per_match,
}
