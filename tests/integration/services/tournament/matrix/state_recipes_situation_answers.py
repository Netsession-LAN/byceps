"""
Recipes of the table "tournament situation × action" (state tables): the
answers to a result – the other side confirms or contests a waiting
report, an admin accepts it, `S` contests a completed result.

In a played situation, the opponent `O` reports its own win in the
match of `S`: a report that waits for the confirmation, or – in a
stage where the winner reports and completed results may be
contested – a completed result. Once all matches are done, the
result of the admins is deleted first and `O` reports it then. Where
no match is played, the answer goes to the match of `S` as it is.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from uuid import uuid4

from byceps.services.tournament import result_deletion

from tests.helpers import generate_token

from .permission_answers import (
    latest_report_id,
    let_the_winner_report_contestably,
    lock_version,
    report_own_win,
)
from .state_recipes_situation import (
    Context,
    Probe,
    Recipe,
    admin_post,
    site_post,
)
from .state_recipes_situation_matches import match_row, result_row
from .state_recipes_situation_prep import solo_match


WAITING = 'pending_confirmation'
COMPLETED = 'completed'
REPORTED_STATES = frozenset({'live_playing'})
COMPLETED_STATES = frozenset({'live_playing', 'live_all_matches_done'})


def _report_by_opponent(ctx: Context, *, state: str) -> None:
    """`O` reports its own win, unless the match is in that state
    already (a preparation runs twice)."""
    match = solo_match(ctx)
    ctx.made['match'] = match
    if match_row(match.id).state == state:
        return
    report_own_win(
        (ctx.party.id, ctx.world.solo.id),
        match,
        ctx.roles['opponent_in_same_match'],
        ctx.world.participant_ids['O'],
    )


def _prepare_waiting_report(ctx: Context) -> None:
    if ctx.base not in REPORTED_STATES:
        ctx.made['match'] = solo_match(ctx)
        return
    _report_by_opponent(ctx, state=WAITING)


def _prepare_completed_report(ctx: Context) -> None:
    match = solo_match(ctx)
    ctx.made['match'] = match
    if ctx.base not in COMPLETED_STATES:
        return
    let_the_winner_report_contestably(match.stage_id)
    if _decided_by_admins(match.id):
        result_deletion.delete_match_result_by_admin(
            ctx.party.id, ctx.world.solo.id, match.id, ctx.admin
        ).unwrap()
    _report_by_opponent(ctx, state=COMPLETED)


def _decided_by_admins(match_id) -> bool:
    result = result_row(match_id)
    return result is not None and result.confirmed_by_admin_id is not None


def _state_is(ctx: Context, *states: str):
    match_id = ctx.made['match'].id
    return lambda c, _: match_row(match_id).state in states


def _answer(ctx: Context, suffix: str, data: dict, *states: str) -> Probe:
    return site_post(
        ctx.roles['solo_participant'],
        ctx.world.solo,
        f'/matches/{ctx.made["match"].id}{suffix}',
        data,
        _state_is(ctx, *states),
    )


def _reason() -> dict[str, str]:
    return {'reason': 'Wrong points ' + generate_token(6)}


def _version(ctx: Context) -> dict[str, str]:
    return {'lock_version': str(lock_version(ctx.made['match'].id))}


def _confirm(ctx: Context) -> Probe:
    return _answer(ctx, '/report/confirm', _version(ctx), COMPLETED)


def _contest(ctx: Context) -> Probe:
    data = _version(ctx) | _reason()
    return _answer(ctx, '/report/contest', data, 'needs_admin_review')


def _contest_completed(ctx: Context) -> Probe:
    return _answer(ctx, '/result/contest', _reason(), 'disputed')


def _accept(ctx: Context) -> Probe:
    match_id = ctx.made['match'].id
    report_id = latest_report_id(match_id) or uuid4()
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/matches/{match_id}/reports/{report_id}/accept',
        None,
        _state_is(ctx, COMPLETED),
    )


_WAITING = 'other side, waiting report'
_COMPLETED = 'switch on, non-reporting side, no follow-up match with a result'

ANSWER_RECIPES = {
    ('site.confirm_match_result', _WAITING): Recipe(
        act=_confirm, prepare=_prepare_waiting_report, before_end=True
    ),
    ('site.contest_match_result', _WAITING): Recipe(
        act=_contest, prepare=_prepare_waiting_report, before_end=True
    ),
    ('admin.match_report_accept', 'open report of a participant'): Recipe(
        act=_accept, prepare=_prepare_waiting_report, before_end=True
    ),
    ('site.contest_completed_match_result', _COMPLETED): Recipe(
        act=_contest_completed,
        prepare=_prepare_completed_report,
        before_end=True,
    ),
}
