"""
Recipe of the table "tournament situation × action" (state tables): set the
host of a FlatOut 2 match.

The tournaments of the situation have no FlatOut 2 stage; the cell
builds a third tournament of the party (free for all, `S` and `O`,
one FlatOut 2 stage, its match generated like the admin form does,
`driver_flatout2.py`) and brings it into the situation: published for
the live ones, canceled by the service; a completed match and the
closed status are written directly.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    stage_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournamentMatch
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.participant_admin_addition import (
    add_user_participant_by_admin,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .driver_flatout2 import flatout2_generation_options
from .state_recipes_situation import Context, Probe, Recipe, admin_post
from .state_recipes_situation_matches import match_row
from .state_recipes_situation_prep import matches, slots_of
from .state_world import DRAFT_SITUATIONS, write_fields


COMPLETED_SITUATIONS = frozenset({'live_all_matches_done', 'closed'})


def _create(ctx: Context):
    tournament = tournament_service.create_tournament(
        ctx.party.id,
        'flatout-' + generate_token(8).lower(),
        ctx.admin,
        TournamentFieldValues(
            title='FlatOut ' + generate_token(6),
            mode=TournamentMode.ffa,
            registration_mode=RegistrationMode.solo,
            game='FlatOut 2',
        ),
    ).unwrap()
    ctx.extra_tournament_ids.add(tournament.id)
    for role in ('solo_participant', 'opponent_in_same_match'):
        add_user_participant_by_admin(
            ctx.party.id, tournament.id, ctx.roles[role], ctx.admin
        ).unwrap()
    return tournament


def _generate(ctx: Context, tournament) -> None:
    stage = stage_service.create_stage(
        ctx.party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.ffa_flatout2_single_elimination,
            name='FlatOut 2',
            settings={},
        ),
        ctx.admin,
    ).unwrap()
    options = flatout2_generation_options(
        ctx.party.id, tournament.id, stage
    ).unwrap()
    match_generation.generate_stage_matches(
        ctx.party.id, tournament.id, stage.id, ctx.admin, options
    ).unwrap()


def _situate(ctx: Context, tournament) -> None:
    if ctx.state in DRAFT_SITUATIONS:
        return
    party_id = ctx.party.id
    tournament_lifecycle_service.publish_tournament(
        party_id, tournament.id, ctx.admin
    ).unwrap()
    if ctx.state in COMPLETED_SITUATIONS:
        db.session.execute(
            update(DbTournamentMatch)
            .filter_by(tournament_id=tournament.id)
            .values(state='completed')
        )
        db.session.commit()
    if ctx.state == 'canceled':
        tournament_lifecycle_service.cancel_tournament(
            party_id, tournament.id, ctx.admin
        ).unwrap()
    if ctx.state == 'closed':
        write_fields(tournament, status='closed', registration_open=False)


def _prepare(ctx: Context) -> None:
    tournament = _create(ctx)
    _generate(ctx, tournament)
    _situate(ctx, tournament)
    match = matches(ctx, tournament)[0]
    ctx.made.update(tournament=tournament, match=match)


def _set_host(ctx: Context) -> Probe:
    match = ctx.made['match']
    current = (match.settings or {}).get('host_participant_id')
    host = next(
        slot.participant_id
        for slot in reversed(slots_of(match))
        if slot.participant_id is not None
        and str(slot.participant_id) != current
    )

    def effect(c, _):
        settings = match_row(match.id).settings_json or {}
        return settings.get('host_participant_id') == str(host)

    return admin_post(
        ctx,
        ctx.made['tournament'],
        f'/matches/{match.id}/host',
        {'host_participant_id': str(host)},
        effect,
    )


FLATOUT2_RECIPES = {
    ('admin.match_host_set', 'FlatOut 2 match without a result'): Recipe(
        act=_set_host, prepare=_prepare
    ),
}
