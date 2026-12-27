"""
Recipes of the table "tournament situation × action" (state tables): the tab
"Structure" of the solo tournament – create the stages from a template,
remove them, set how many advance into the following stage.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import StageType

from .state_recipes_situation import Context, Probe, Recipe, admin_post
from .state_recipes_situation_prep import (
    add_source_stage,
    add_stage,
    drop_stages,
    ensure_matches,
    ensure_stage,
    stages,
    tournament_row,
    write_stage_settings,
)
from .state_world import write_fields


def _template_data(key: str, **fields: str) -> dict[str, str]:
    """Return the form data of a template; its fields carry the
    template's key as prefix."""
    return {'template': key} | {
        f'{key}-{name}': value for name, value in fields.items()
    }


SINGLE_ELIMINATION = _template_data('single_elimination', main_stage_size='8')
FFA_KNOCKOUT = _template_data(
    'ffa_knockout', main_stage_size='8', max_players_per_match='4'
)
QUALIFIER_COUNT = 3


def _prepare_no_stages(ctx: Context) -> None:
    drop_stages(ctx.world.solo)


def _prepare_limit_above_main_size(ctx: Context) -> None:
    drop_stages(ctx.world.solo)
    write_fields(ctx.world.solo, participant_limit=16)


def _prepare_stage(ctx: Context) -> None:
    ensure_stage(ctx, ctx.world.solo)


def _create(ctx: Context, data: dict, stage_type: StageType) -> Probe:
    def effect(c, _):
        created = stages(c, c.world.solo)
        return bool(created) and created[-1].type == stage_type

    return admin_post(ctx, ctx.world.solo, '/structure', dict(data), effect)


def _create_single_elimination(ctx: Context) -> Probe:
    return _create(ctx, SINGLE_ELIMINATION, StageType.single_elimination)


def _create_ffa(ctx: Context) -> Probe:
    probe = _create(ctx, FFA_KNOCKOUT, StageType.ffa_single_elimination)
    effect = probe.effect
    return Probe(
        app=probe.app,
        user=probe.user,
        call=probe.call,
        effect=lambda c, r: (
            effect(c, r) and tournament_row(c.world.solo).mode == 'ffa'
        ),
    )


def _delete(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        '/structure/delete',
        None,
        lambda c, _: not stages(c, c.world.solo),
    )


def _prepare_drawn(ctx: Context) -> None:
    ensure_matches(ctx, ctx.world.solo)


# --- the number of qualifiers ("advance") -------------------------------------


def _prepare_follow_up(ctx: Context) -> None:
    """A stage that takes the best of a group stage, nothing drawn in
    it."""
    first = add_source_stage(ctx, ctx.world.solo)
    ctx.made['stage'] = add_stage(
        ctx,
        ctx.world.solo,
        settings={
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(first.id)],
            'qualifier_selection_mode': 'per_stage',
            'qualifier_top_n': 2,
        },
    )


def _prepare_drawn_follow_up(ctx: Context) -> None:
    """The first stage of the tournament, drawn, made a follow-up stage
    of a group stage."""
    ensure_matches(ctx, ctx.world.solo)
    drawn = stages(ctx, ctx.world.solo)[0]
    source = add_source_stage(ctx, ctx.world.solo)
    ctx.made['stage'] = drawn
    ctx.made['source'] = source
    _link(drawn, source)


def _link(target, source) -> None:
    write_stage_settings(
        target,
        participant_source_mode='stage_qualifiers',
        qualifier_source_stage_ids=[str(source.id)],
        qualifier_selection_mode='per_stage',
        qualifier_top_n=2,
    )


def _prepare_plain_stage(ctx: Context) -> None:
    ctx.made['stage'] = ensure_stage(ctx, ctx.world.solo)


def _advance(ctx: Context) -> Probe:
    stage_id = ctx.made['stage'].id

    def effect(c, _):
        stage = next(s for s in stages(c, c.world.solo) if s.id == stage_id)
        return (stage.settings or {}).get('qualifier_top_n') == QUALIFIER_COUNT

    return admin_post(
        ctx,
        ctx.world.solo,
        f'/stages/{stage_id}/advance',
        {'qualifier_top_n': str(QUALIFIER_COUNT)},
        effect,
    )


CREATE = 'admin.structure_create'
DELETE = 'admin.structure_delete'
ADVANCE = 'admin.stage_advance_update'

STRUCTURE_RECIPES = {
    (CREATE, 'template single elimination, tournament without stages'): Recipe(
        act=_create_single_elimination, prepare=_prepare_no_stages
    ),
    (CREATE, 'template of the other mode (FFA), tournament without stages'): (
        Recipe(act=_create_ffa, prepare=_prepare_no_stages)
    ),
    (CREATE, 'tournament already has stages'): Recipe(
        act=_create_single_elimination, prepare=_prepare_stage
    ),
    (
        CREATE,
        'participant limit above the main stage size, no preliminary',
    ): Recipe(
        act=_create_single_elimination, prepare=_prepare_limit_above_main_size
    ),
    (DELETE, 'stages, nothing drawn'): Recipe(
        act=_delete, prepare=_prepare_stage
    ),
    (DELETE, 'a stage drawn'): Recipe(act=_delete, prepare=_prepare_drawn),
    (ADVANCE, 'follow-up stage, nothing drawn'): Recipe(
        act=_advance, prepare=_prepare_follow_up
    ),
    (ADVANCE, 'follow-up stage drawn'): Recipe(
        act=_advance, prepare=_prepare_drawn_follow_up
    ),
    (ADVANCE, 'stage without source stages'): Recipe(
        act=_advance, prepare=_prepare_plain_stage
    ),
}
