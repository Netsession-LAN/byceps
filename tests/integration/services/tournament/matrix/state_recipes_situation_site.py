"""
Recipes of the table "tournament situation × action" (state tables): the
actions of players on the website – register, create or join a team,
unregister, check in, report a result, write in the match chat.

The newcomer (a ticket, no participation) registers, creates and
joins; `S` acts in the solo tournament, member `M` in team `A`.
"Before" and "after the roster lock" are times written directly.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatchChatMessage,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)

from tests.helpers import generate_token

from .state_recipes_situation import Context, Probe, Recipe, site_post
from .state_recipes_situation_matches import match_row
from .state_recipes_situation_participants import ACTIVE, team_member_role
from .state_recipes_situation_prep import (
    checkin_window,
    participant_of_user,
    participant_row,
    registration_window,
    roster_lock_ahead,
    roster_lock_passed,
    solo_match,
)
from .state_recipes_situation_teams import TEAM_RECIPES


SITE_UNREGISTER = 'site.unregister'


def member_in_tournament(tournament, user) -> bool:
    db.session.expire_all()
    return (
        db.session.scalar(
            select(DbTournamentTeamMember.id)
            .join(
                DbTournamentParticipant,
                DbTournamentParticipant.id
                == DbTournamentTeamMember.participant_id,
            )
            .filter(DbTournamentParticipant.tournament_id == tournament.id)
            .filter(DbTournamentParticipant.status.in_(ACTIVE))
            .filter(DbTournamentTeamMember.user_id == user.id)
        )
        is not None
    )


# --- registration -------------------------------------------------------------


def _prepare_solo_registration(ctx: Context) -> None:
    registration_window(ctx, ctx.world.solo)


def _register(ctx: Context) -> Probe:
    newcomer = ctx.players['newcomer']

    def effect(c, _):
        row = participant_of_user(c.world.solo, newcomer)
        return row is not None and row.status in ACTIVE

    return site_post(newcomer, ctx.world.solo, '/register', None, effect)


def _before_lock(ctx: Context) -> None:
    roster_lock_ahead(ctx, ctx.world.team)


def _after_lock(ctx: Context) -> None:
    roster_lock_passed(ctx.world.team)


def _create_team(ctx: Context) -> Probe:
    newcomer = ctx.players['newcomer']
    return site_post(
        newcomer,
        ctx.world.team,
        '/teams/create',
        {'name': 'New team ' + generate_token(6)},
        lambda c, _: member_in_tournament(c.world.team, newcomer),
    )


def _join_team(ctx: Context) -> Probe:
    newcomer = ctx.players['newcomer']
    return site_post(
        newcomer,
        ctx.world.team,
        '/teams/join',
        {'invite_code': ctx.world.invite_code},
        lambda c, _: member_in_tournament(c.world.team, newcomer),
    )


def _unregister_solo(ctx: Context) -> Probe:
    participant_id = ctx.world.participant_ids['S']

    def effect(c, _):
        row = participant_row(participant_id)
        return row is None or row.status not in ACTIVE

    user = ctx.roles['solo_participant']
    return site_post(user, ctx.world.solo, '/unregister', None, effect)


def _unregister_member(ctx: Context) -> Probe:
    member = ctx.roles['team_member']
    team_id = ctx.world.participant_ids['A']
    return site_post(
        member,
        ctx.world.team,
        '/unregister',
        None,
        lambda c, _: team_member_role(team_id, member) is None,
    )


def _prepare_checkin(ctx: Context) -> None:
    checkin_window(ctx, ctx.world.solo)


def _check_in(ctx: Context) -> Probe:
    participant_id = ctx.world.participant_ids['S']

    def effect(c, _):
        return participant_row(participant_id).checkin_state == 'checked_in'

    user = ctx.roles['solo_participant']
    return site_post(user, ctx.world.solo, '/checkin', None, effect)


# --- match ------------------------------------------------------------------


def _prepare_match(ctx: Context) -> None:
    ctx.made['match'] = solo_match(ctx)


def _report(ctx: Context) -> Probe:
    match_id = ctx.made['match'].id

    def effect(c, _):
        state = match_row(match_id).state
        return state in {'pending_confirmation', 'completed'}

    return site_post(
        ctx.roles['solo_participant'],
        ctx.world.solo,
        f'/matches/{match_id}/report',
        {'slot_1_points': '2', 'slot_2_points': '1'},
        effect,
    )


def _chat_count(match_id) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count(DbTournamentMatchChatMessage.id)).filter_by(
            match_id=match_id
        )
    )


def _chat(ctx: Context) -> Probe:
    match_id = ctx.made['match'].id
    count = _chat_count(match_id)
    return site_post(
        ctx.roles['solo_participant'],
        ctx.world.solo,
        f'/matches/{match_id}/chat',
        {'body': 'Good luck ' + generate_token(6)},
        lambda c, _: _chat_count(match_id) == count + 1,
    )


SITE_RECIPES = {
    ('site.register', 'solo tournament'): Recipe(
        act=_register, prepare=_prepare_solo_registration
    ),
    ('site.create_team', 'team tournament, before the roster lock'): Recipe(
        act=_create_team, prepare=_before_lock
    ),
    ('site.join_team', 'team tournament, before the roster lock'): Recipe(
        act=_join_team, prepare=_before_lock
    ),
    ('site.create_team', 'after the roster lock'): Recipe(
        act=_create_team, prepare=_after_lock
    ),
    ('site.join_team', 'after the roster lock'): Recipe(
        act=_join_team, prepare=_after_lock
    ),
    (SITE_UNREGISTER, 'solo / captain (whole team)'): Recipe(
        act=_unregister_solo
    ),
    (SITE_UNREGISTER, 'team member, before the roster lock'): Recipe(
        act=_unregister_member, prepare=_before_lock
    ),
    (SITE_UNREGISTER, 'team member, after the roster lock'): Recipe(
        act=_unregister_member, prepare=_after_lock
    ),
    (
        'site.check_in_participant',
        'tournament with check-in, solo or captain',
    ): (Recipe(act=_check_in, prepare=_prepare_checkin)),
    (
        'site.report_match_result',
        'match ready, the report mode allows it',
    ): Recipe(act=_report, prepare=_prepare_match),
    ('site.post_match_chat', 'participant of the match'): Recipe(
        act=_chat, prepare=_prepare_match
    ),
    **TEAM_RECIPES,
}
