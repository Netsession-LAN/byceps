"""
Recipes of the table "tournament situation × action" (state tables): what a
captain does with the team on the website – name, picture, invite
code, captain, members, ready.

Captain `C` acts for team `A` (member `M`); the invalid team size is
that of team `Y` (captain `y1`). A team state the variant needs and no
service gives in the situation (`A` not ready while playing, `Y`
without its second player) is written directly.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image
from sqlalchemy import delete, update

from byceps.database import db
from byceps.services.tournament import team_captain_service
from byceps.services.tournament.dbmodels import (
    DbTournamentParticipant,
    DbTournamentTeamMember,
)

from tests.helpers import generate_token

from .state_recipes_situation import Context, Probe, Recipe, site_post
from .state_recipes_situation_participants import team_member_role
from .state_recipes_situation_prep import (
    participant_row,
    roster_lock_ahead,
    roster_lock_passed,
)


SITE_SET_TEAM_READY_STATE = 'site.set_team_ready_state'


def _team_a(ctx: Context):
    return ctx.world.participant_ids['A']


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


def _captain_post(ctx: Context, suffix: str, data=None, effect=None) -> Probe:
    return site_post(
        ctx.roles['captain'],
        ctx.world.team,
        f'/teams/{_team_a(ctx)}{suffix}',
        data,
        effect,
    )


def _before_lock(ctx: Context) -> None:
    roster_lock_ahead(ctx, ctx.world.team)


def _after_lock(ctx: Context) -> None:
    roster_lock_passed(ctx.world.team)


def _rename(ctx: Context) -> Probe:
    name = 'Renamed ' + generate_token(6)
    team_id = _team_a(ctx)
    return _captain_post(
        ctx,
        '/update',
        {'name': name},
        lambda c, _: participant_row(team_id).name == name,
    )


def _picture(ctx: Context) -> Probe:
    team_id = _team_a(ctx)
    row = participant_row(team_id)
    name, logo_url = row.name, row.logo_url
    return _captain_post(
        ctx,
        '/update',
        {'name': name, 'logo_file': (_png(), 'logo.png')},
        lambda c, _: participant_row(team_id).logo_url not in {None, logo_url},
    )


def _regenerate_code(ctx: Context) -> Probe:
    team_id = _team_a(ctx)
    before = participant_row(team_id).invite_code
    return _captain_post(
        ctx,
        '/invite-code/regenerate',
        None,
        lambda c, _: participant_row(team_id).invite_code != before,
    )


def _assign_captain(ctx: Context) -> Probe:
    member = ctx.roles['team_member']
    team_id = _team_a(ctx)
    return _captain_post(
        ctx,
        f'/members/{member.id}/captain',
        None,
        lambda c, _: team_member_role(team_id, member) == 'captain',
    )


def _remove_member(ctx: Context) -> Probe:
    member = ctx.roles['team_member']
    team_id = _team_a(ctx)
    return _captain_post(
        ctx,
        f'/members/{member.id}/remove',
        None,
        lambda c, _: team_member_role(team_id, member) is None,
    )


def _add_member(ctx: Context) -> Probe:
    newcomer = ctx.players['newcomer']
    team_id = _team_a(ctx)
    return _captain_post(
        ctx,
        '/members/add',
        {'screen_name': newcomer.screen_name},
        lambda c, _: team_member_role(team_id, newcomer) is not None,
    )


# --- ready --------------------------------------------------------------------


def _write_status(participant_id, status: str) -> None:
    db.session.execute(
        update(DbTournamentParticipant)
        .filter_by(id=participant_id)
        .values(status=status)
    )
    db.session.commit()


def _prepare_not_ready(ctx: Context) -> None:
    if participant_row(_team_a(ctx)).status != 'forming':
        _write_status(_team_a(ctx), 'forming')


def _prepare_ready(ctx: Context) -> None:
    if ctx.is_draft:
        team_captain_service.set_managed_team_ready_state(
            ctx.party.id,
            ctx.world.team.id,
            _team_a(ctx),
            ctx.roles['captain'],
            ready=True,
        ).unwrap()


def _prepare_too_small(ctx: Context) -> None:
    """Team `Y` without its second player."""
    team_id = ctx.world.participant_ids['Y']
    db.session.execute(
        delete(DbTournamentTeamMember)
        .filter_by(participant_id=team_id)
        .filter(DbTournamentTeamMember.user_id == ctx.players['y2'].id)
    )
    db.session.commit()
    _write_status(team_id, 'forming')


def _ready(ctx: Context, team_key: str, ready: bool) -> Probe:
    team_id = ctx.world.participant_ids[team_key]
    captain = ctx.roles['captain'] if team_key == 'A' else ctx.players['y1']
    status = 'ready' if ready else 'forming'
    return site_post(
        captain,
        ctx.world.team,
        f'/teams/{team_id}/ready',
        {'ready': 'true' if ready else 'false'},
        lambda c, _: participant_row(team_id).status == status,
    )


def _team_recipes() -> dict:
    recipes = {
        ('site.update_team', 'name'): Recipe(act=_rename),
        ('site.update_team', 'picture'): Recipe(act=_picture),
        (SITE_SET_TEAM_READY_STATE, 'to ready, size valid'): Recipe(
            act=lambda ctx: _ready(ctx, 'A', True), prepare=_prepare_not_ready
        ),
        (SITE_SET_TEAM_READY_STATE, 'to not ready'): Recipe(
            act=lambda ctx: _ready(ctx, 'A', False), prepare=_prepare_ready
        ),
        (SITE_SET_TEAM_READY_STATE, 'to ready, size invalid'): Recipe(
            act=lambda ctx: _ready(ctx, 'Y', True), prepare=_prepare_too_small
        ),
    }
    for action, act in (
        ('site.regenerate_team_invite_code', _regenerate_code),
        ('site.assign_team_captain', _assign_captain),
        ('site.remove_team_member', _remove_member),
        ('site.add_team_member', _add_member),
    ):
        recipes[(action, 'before the roster lock')] = Recipe(
            act=act, prepare=_before_lock
        )
        recipes[(action, 'after the roster lock')] = Recipe(
            act=act, prepare=_after_lock
        )
    return recipes


TEAM_RECIPES = _team_recipes()
