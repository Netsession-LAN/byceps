"""
Recipes of the table "tournament situation × action" (state tables): the
admin actions on participants and teams – add, create a team, change
its members and captain, remove, disqualify, status, seed, check-in.

Solo actions go to `S` of the solo tournament, team actions to team
`A` (captain `C`, member `M`) of the team tournament; the newcomer has
a ticket and takes part nowhere.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentParticipant,
    DbTournamentTeamMember,
)

from tests.helpers import generate_token

from .state_recipes_situation import Context, Probe, Recipe, admin_post
from .state_recipes_situation_prep import (
    checkin_window,
    participant_of_user,
    participant_row,
    tournament_row,
)


ACTIVE = frozenset({'forming', 'ready', 'checked_in', 'locked'})


def team_member_role(participant_id, user) -> str | None:
    db.session.expire_all()
    return db.session.scalar(
        select(DbTournamentTeamMember.role).filter_by(
            participant_id=participant_id, user_id=user.id
        )
    )


def _solo_id(ctx: Context):
    return ctx.world.participant_ids['S']


def _team_id(ctx: Context):
    return ctx.world.participant_ids['A']


def _participant_add(ctx: Context) -> Probe:
    newcomer = ctx.players['newcomer']

    def effect(c, _):
        row = participant_of_user(c.world.solo, newcomer)
        return row is not None and row.status in ACTIVE

    return admin_post(
        ctx,
        ctx.world.solo,
        '/participants/add',
        {'screen_name': newcomer.screen_name},
        effect,
    )


def _team_create(ctx: Context) -> Probe:
    name = 'Admin team ' + generate_token(6)

    def effect(c, _):
        db.session.expire_all()
        return (
            db.session.scalar(
                select(DbTournamentParticipant.id).filter_by(
                    tournament_id=c.world.team.id, name=name
                )
            )
            is not None
        )

    return admin_post(
        ctx,
        ctx.world.team,
        '/teams/create',
        {
            'name': name,
            'captain_screen_name': ctx.players['newcomer'].screen_name,
        },
        effect,
    )


def _team_member_add(ctx: Context) -> Probe:
    newcomer = ctx.players['newcomer']
    return admin_post(
        ctx,
        ctx.world.team,
        f'/teams/{_team_id(ctx)}/members/add',
        {'screen_name': newcomer.screen_name},
        lambda c, _: team_member_role(_team_id(c), newcomer) is not None,
    )


def _team_member_remove(ctx: Context) -> Probe:
    member = ctx.roles['team_member']
    return admin_post(
        ctx,
        ctx.world.team,
        f'/teams/{_team_id(ctx)}/members/{member.id}/remove',
        None,
        lambda c, _: team_member_role(_team_id(c), member) is None,
    )


def _team_captain_set(ctx: Context) -> Probe:
    member = ctx.roles['team_member']
    return admin_post(
        ctx,
        ctx.world.team,
        f'/teams/{_team_id(ctx)}/captain',
        {'member_user_id': str(member.id)},
        lambda c, _: team_member_role(_team_id(c), member) == 'captain',
    )


def _status_of(participant_id, status: str):
    return lambda c, _: participant_row(participant_id).status == status


def _participant_remove(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/participants/{_solo_id(ctx)}/remove',
        {'comment': 'Removed for the cell'},
        _status_of(_solo_id(ctx), 'dropped'),
    )


def _participant_disqualify(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/participants/{_solo_id(ctx)}/disqualify',
        {'reason_code': 'rules_violation', 'comment': 'Disqualified'},
        _status_of(_solo_id(ctx), 'dropped'),
    )


def _participant_set_status(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.team,
        f'/participants/{_team_id(ctx)}/status',
        {'status': 'locked'},
        _status_of(_team_id(ctx), 'locked'),
    )


def _participant_set_seed(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/participants/{_solo_id(ctx)}/seed',
        {'seed': '1'},
        lambda c, _: participant_row(_solo_id(c)).seed == 1,
    )


def _prepare_checkin_window(ctx: Context) -> None:
    checkin_window(ctx, ctx.world.solo)


def _participant_set_checkin(ctx: Context) -> Probe:
    def effect(c, _):
        return participant_row(_solo_id(c)).checkin_state == 'checked_in'

    return admin_post(
        ctx,
        ctx.world.solo,
        f'/participants/{_solo_id(ctx)}/checkin',
        {'checked_in': '1'},
        effect,
    )


def _checkin_end(ctx: Context) -> Probe:
    """End the open window now: it closes before the request is over."""

    def effect(c, _):
        close_at = tournament_row(c.world.solo).checkin_close_at
        return close_at is not None and close_at <= datetime.utcnow()

    return admin_post(ctx, ctx.world.solo, '/checkin/end', None, effect)


PARTICIPANT_RECIPES = {
    ('admin.participant_add', ''): Recipe(act=_participant_add),
    ('admin.team_create', ''): Recipe(act=_team_create),
    ('admin.team_member_add', ''): Recipe(act=_team_member_add),
    ('admin.team_member_remove', ''): Recipe(act=_team_member_remove),
    ('admin.team_captain_set', ''): Recipe(act=_team_captain_set),
    ('admin.participant_remove', ''): Recipe(act=_participant_remove),
    ('admin.participant_disqualify', ''): Recipe(act=_participant_disqualify),
    (
        'admin.participant_set_status',
        'forming/ready/locked (teams only)',
    ): Recipe(act=_participant_set_status),
    ('admin.participant_set_seed', ''): Recipe(act=_participant_set_seed),
    ('admin.participant_set_checkin', 'tournament with check-in'): Recipe(
        act=_participant_set_checkin, prepare=_prepare_checkin_window
    ),
    ('admin.checkin_end', 'tournament with a check-in window'): Recipe(
        act=_checkin_end, prepare=_prepare_checkin_window
    ),
}
