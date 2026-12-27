"""
Recipes of the table "tournament situation × action" (state tables): the
stages of the solo tournament – create, change, delete, participant
source, generate, reset.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.generation_participants import (
    get_stage_generation_participants,
)

from .state_recipes_situation import Context, Probe, Recipe, admin_post
from .state_recipes_situation_prep import (
    add_source_stage,
    add_stage,
    checkin_window,
    ensure_matches,
    ensure_stage,
    matches,
    stages,
)
from .state_recipes_situation_structure import STRUCTURE_RECIPES
from .state_world import check_in_by_admin


def _stage_by_id(ctx: Context, stage_id):
    return next(
        (s for s in stages(ctx, ctx.world.solo) if s.id == stage_id), None
    )


# --- stages -------------------------------------------------------------------


def _stage_create(ctx: Context) -> Probe:
    count = len(stages(ctx, ctx.world.solo))
    return admin_post(
        ctx,
        ctx.world.solo,
        '/stages',
        {'type': 'single_elimination', 'name': 'New stage'},
        lambda c, _: len(stages(c, c.world.solo)) == count + 1,
    )


def _prepare_stage(ctx: Context) -> None:
    ctx.made['stage'] = ensure_stage(ctx, ctx.world.solo)


def _prepare_empty_stage(ctx: Context) -> None:
    """A stage of its own that nothing has been drawn in, after a group
    stage it may take the best of."""
    ctx.made['first'] = add_source_stage(ctx, ctx.world.solo)
    ctx.made['stage'] = add_stage(ctx, ctx.world.solo)


def _prepare_empty_target(ctx: Context) -> None:
    """The first stage if nothing is drawn in it, otherwise a stage of
    its own after it."""
    first = ensure_stage(ctx, ctx.world.solo)
    empty = not matches(ctx, ctx.world.solo, first)
    ctx.made['stage'] = first if empty else add_stage(ctx, ctx.world.solo)


def _type_changed(ctx: Context) -> Probe:
    stage_id = ctx.made['stage'].id

    def effect(c, _):
        stage = _stage_by_id(c, stage_id)
        return stage is not None and stage.type.value == 'double_elimination'

    return admin_post(
        ctx,
        ctx.world.solo,
        f'/stages/{stage_id}/update',
        {'type': 'double_elimination', 'name': 'Changed'},
        effect,
    )


def _stage_delete(ctx: Context) -> Probe:
    stage_id = ctx.made['stage'].id
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/stages/{stage_id}/delete',
        None,
        lambda c, _: _stage_by_id(c, stage_id) is None,
    )


def _source_from_first(ctx: Context) -> Probe:
    stage_id = ctx.made['stage'].id

    def effect(c, _):
        settings = _stage_by_id(c, stage_id).settings or {}
        return settings.get('participant_source_mode') == 'stage_qualifiers'

    return admin_post(
        ctx,
        ctx.world.solo,
        f'/stages/{stage_id}/participant-source',
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(ctx.made['first'].id)],
            'qualifier_top_n': '2',
        },
        effect,
    )


def _prepare_drawn_stage(ctx: Context) -> None:
    ensure_matches(ctx, ctx.world.solo)
    ctx.made['stage'] = stages(ctx, ctx.world.solo)[0]


def _source_of_drawn_stage(ctx: Context) -> Probe:
    stage_id = ctx.made['stage'].id

    def effect(c, _):
        settings = _stage_by_id(c, stage_id).settings or {}
        return settings.get('participant_source_mode') == 'tournament'

    return admin_post(
        ctx,
        ctx.world.solo,
        f'/stages/{stage_id}/participant-source',
        {'participant_source_mode': 'tournament'},
        effect,
    )


# --- generate and reset -------------------------------------------------------


def _prepare_empty_stage_with_checkin(ctx: Context) -> None:
    """A check-in window; `S` and `O` checked in (by the admin, with
    the window opened for it)."""
    checkin_window(ctx, ctx.world.solo)
    for key in ('S', 'O'):
        check_in_by_admin(
            ctx.party.id,
            ctx.world.solo,
            ctx.world.participant_ids[key],
            ctx.admin,
        )
    _prepare_empty_target(ctx)


def _generate(ctx: Context) -> Probe:
    stage = ctx.made['stage']
    result = get_stage_generation_participants(
        ctx.party.id, ctx.world.solo.id, stage.id
    )
    ids = [str(p.id) for p in result.unwrap()] if result.is_ok() else []
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/stages/{stage.id}/generate',
        {'auto_seed_participant_ids': ids},
        lambda c, _: bool(matches(c, c.world.solo, stage)),
    )


def _reset(ctx: Context) -> Probe:
    stage = ctx.made['stage']
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/stages/{stage.id}/reset',
        None,
        lambda c, _: not matches(c, c.world.solo, stage),
    )


STAGE_RECIPES = {
    ('admin.stage_create', ''): Recipe(act=_stage_create),
    ('admin.stage_update', ''): Recipe(
        act=_type_changed, prepare=_prepare_stage
    ),
    ('admin.stage_delete', ''): Recipe(
        act=_stage_delete, prepare=_prepare_stage
    ),
    (
        'admin.stage_update',
        'stage empty, change the type of the preliminary',
    ): Recipe(act=_type_changed, prepare=_prepare_empty_target),
    ('admin.stage_participant_source_update', 'stage empty'): Recipe(
        act=_source_from_first, prepare=_prepare_empty_stage
    ),
    ('admin.stage_participant_source_update', 'stage drawn'): Recipe(
        act=_source_of_drawn_stage, prepare=_prepare_drawn_stage
    ),
    (
        'admin.stage_generate',
        'tournament without check-in, stage empty',
    ): Recipe(act=_generate, prepare=_prepare_empty_target),
    ('admin.stage_generate', 'tournament with check-in, stage empty'): Recipe(
        act=_generate, prepare=_prepare_empty_stage_with_checkin
    ),
    ('admin.stage_reset', 'stage drawn'): Recipe(
        act=_reset, prepare=_prepare_drawn_stage
    ),
    **STRUCTURE_RECIPES,
}
