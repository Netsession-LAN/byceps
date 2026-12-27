"""
Recipes of the table "tournament situation × action" (state tables): the
admin actions on a match – result, correction, walkover, dispute,
delete the result, reschedule, set a slot, set the lineup of all
slots with one form – and the timer that sends
unconfirmed results to the admin review.

The match is the one of `S` in the solo tournament (generated in the
preparation where the situation has none). A slot fed by an earlier
match needs a second round: four players in the solo tournament of a
draft, the four teams of the team tournament otherwise.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import result_service
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
)
from byceps.services.tournament.confirmation_timeout import (
    resolve_pending_confirmations,
)
from byceps.services.tournament.participant_admin_addition import (
    add_user_participant_by_admin,
)

from tests.helpers import generate_token

from .permission_requests import snapshot
from .permission_world import HOUR
from .state_recipes_situation import Context, Probe, Recipe, admin_post
from .state_recipes_situation_prep import (
    PLAYED_SITUATIONS,
    enter_result,
    ensure_matches,
    matches,
    participant_of_user,
    slots_of,
    solo_match,
)
from .state_requests import Observation


NO_CHANGE = 'nothing changed'


def match_row(match_id) -> DbTournamentMatch:
    db.session.expire_all()
    return db.session.get(DbTournamentMatch, match_id)


def result_row(match_id) -> DbTournamentMatchResult | None:
    db.session.expire_all()
    return db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=match_id)
    )


def _state_is(match_id, *states: str):
    return lambda c, _: match_row(match_id).state in states


def _prepare_match(ctx: Context) -> None:
    ctx.made['match'] = solo_match(ctx)


def _prepare_match_with_result(ctx: Context) -> None:
    match = solo_match(ctx)
    if match_row(match.id).state != 'completed' and (
        ctx.base in PLAYED_SITUATIONS
    ):
        enter_result(ctx, ctx.world.solo, match)
    ctx.made['match'] = match


def _match_post(ctx: Context, suffix: str, data=None, effect=None) -> Probe:
    url = f'/matches/{ctx.made["match"].id}{suffix}'
    return admin_post(ctx, ctx.world.solo, url, data, effect)


def _set_result(ctx: Context) -> Probe:
    return _match_post(
        ctx,
        '/result',
        {'slot_1_points': '2', 'slot_2_points': '1', 'comment': 'Result'},
        _state_is(ctx.made['match'].id, 'completed'),
    )


def _correct_result(ctx: Context) -> Probe:
    match_id = ctx.made['match'].id

    def effect(c, _):
        row = result_row(match_id)
        return row is not None and row.winner_slot == 2  # noqa: PLR2004

    return _match_post(
        ctx,
        '/result',
        {'slot_1_points': '0', 'slot_2_points': '3', 'comment': 'Corrected'},
        effect,
    )


def _walkover(ctx: Context) -> Probe:
    return _match_post(
        ctx,
        '/walkover',
        {'winner_slot': '1', 'comment': 'No show'},
        _state_is(ctx.made['match'].id, 'completed'),
    )


def _dispute(ctx: Context) -> Probe:
    return _match_post(
        ctx,
        '/dispute',
        {'reason_code': 'admin_dispute', 'comment': 'Checking'},
        _state_is(ctx.made['match'].id, 'disputed'),
    )


def _delete_result(ctx: Context) -> Probe:
    match_id = ctx.made['match'].id
    return _match_post(
        ctx,
        '/result/delete',
        {'comment': 'Wrong result'},
        lambda c, _: result_row(match_id) is None,
    )


def _reschedule(ctx: Context) -> Probe:
    match_id = ctx.made['match'].id
    before = match_row(match_id).scheduled_at
    return _match_post(
        ctx,
        '/reschedule',
        {'scheduled_at': '2027-01-03T18:00', 'comment': 'Moved'},
        lambda c, _: match_row(match_id).scheduled_at not in {None, before},
    )


# --- slots ------------------------------------------------------------------


def _prepare_open_slot(ctx: Context) -> None:
    """The match of `S`; in a draft, a newcomer to put into it."""
    ctx.made['match'] = solo_match(ctx)
    ctx.made['slot_no'] = 2
    newcomer = ctx.players['newcomer']
    if ctx.is_draft:
        add_user_participant_by_admin(
            ctx.party.id, ctx.world.solo.id, newcomer, ctx.admin
        )
    row = participant_of_user(ctx.world.solo, newcomer)
    ctx.made['participant_id'] = (
        row.id if row is not None else ctx.world.participant_ids['O']
    )
    ctx.made['tournament'] = ctx.world.solo


def _prepare_fed_slot(ctx: Context) -> None:
    """The first slot of a second-round match."""
    tournament = ctx.world.solo if ctx.is_draft else ctx.world.team
    if ctx.is_draft:
        for name in ('x1', 'x2'):
            add_user_participant_by_admin(
                ctx.party.id, tournament.id, ctx.players[name], ctx.admin
            ).unwrap()
    ensure_matches(ctx, tournament)
    later = [m for m in matches(ctx, tournament) if m.round_no > 1]
    ctx.made['match'] = later[0]
    ctx.made['slot_no'] = 1
    first = slots_of(matches(ctx, tournament)[0])[0]
    ctx.made['participant_id'] = first.participant_id
    ctx.made['tournament'] = tournament


def _set_slot(ctx: Context) -> Probe:
    match_id, slot_no = ctx.made['match'].id, ctx.made['slot_no']
    participant_id = ctx.made['participant_id']

    def effect(c, _):
        slot = slots_of(match_row(match_id))[slot_no - 1]
        return slot.participant_id == participant_id

    return admin_post(
        ctx,
        ctx.made['tournament'],
        f'/matches/{match_id}/slots/{slot_no}',
        {'participant_id': str(participant_id), 'comment': 'Set by hand'},
        effect,
    )


def _prepare_lineup_change(ctx: Context) -> None:
    """Like a single slot; where the slot already holds that
    participant (no newcomer outside a draft), the form puts the one of
    the other slot there, so it changes something."""
    _prepare_open_slot(ctx)
    slots = slots_of(match_row(ctx.made['match'].id))
    if (
        slots[ctx.made['slot_no'] - 1].participant_id
        == ctx.made['participant_id']
    ):
        ctx.made['participant_id'] = slots[0].participant_id


def _set_slots(ctx: Context) -> Probe:
    """The lineup form of all slots, with one slot changed."""
    match_id, slot_no = ctx.made['match'].id, ctx.made['slot_no']
    participant_id = ctx.made['participant_id']
    value = '' if participant_id is None else str(participant_id)

    def effect(c, _):
        slot = slots_of(match_row(match_id))[slot_no - 1]
        return slot.participant_id == participant_id

    return admin_post(
        ctx,
        ctx.made['tournament'],
        f'/matches/{match_id}/slots',
        {
            f'participant_id_{slot_no}': value,
            'comment': 'Set by hand',
        },
        effect,
    )


# --- timer --------------------------------------------------------------------


def _prepare_pending_confirmation(ctx: Context) -> None:
    """In a played situation, `S` reports a result the opponent did not
    confirm in time (the deadline written into the past)."""
    if ctx.base != 'live_playing':
        return
    match = solo_match(ctx)
    result_service.report_result(
        ctx.party.id,
        ctx.world.solo.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=ctx.roles['solo_participant'].id,
            idempotency_key='t-' + generate_token(),
            winner_slot=1,
            score={'display': '2:1', 'slots': {'1': 2, '2': 1}},
        ),
    ).unwrap()
    db.session.execute(
        update(DbTournamentMatch)
        .filter_by(id=match.id)
        .values(confirmation_deadline_at=datetime.utcnow() - HOUR)
    )
    db.session.commit()
    ctx.made['match'] = match


def _run_timer(ctx: Context) -> Observation:
    """The timer gives no message; it counts as refused if it changed
    nothing."""
    ids = (ctx.tournament_ids, ctx.world.party_ids)
    before = snapshot(*ids)
    resolve_pending_confirmations()
    changed = snapshot(*ids) != before
    match = ctx.made.get('match')
    return Observation(
        status=200,
        errors=[] if changed else [NO_CHANGE],
        changed=changed,
        effect=None
        if match is None
        else match_row(match.id).state in {'needs_admin_review', 'completed'},
    )


MATCH_RECIPES = {
    ('admin.match_set_result', 'new result'): Recipe(
        act=_set_result, prepare=_prepare_match
    ),
    ('admin.match_set_result', 'correction of an existing result'): (
        Recipe(
            act=_correct_result,
            prepare=_prepare_match_with_result,
            before_end=True,
        )
    ),
    ('admin.match_set_walkover', ''): Recipe(
        act=_walkover, prepare=_prepare_match
    ),
    ('admin.match_dispute', ''): Recipe(act=_dispute, prepare=_prepare_match),
    ('admin.match_delete_result', ''): Recipe(
        act=_delete_result,
        prepare=_prepare_match_with_result,
        before_end=True,
    ),
    ('admin.match_reschedule', ''): Recipe(
        act=_reschedule, prepare=_prepare_match
    ),
    (
        'admin.match_slot_set',
        'slot not fed by an earlier match, no result',
    ): Recipe(act=_set_slot, prepare=_prepare_open_slot),
    ('admin.match_slot_set', 'slot fed by an earlier match'): Recipe(
        act=_set_slot, prepare=_prepare_fed_slot
    ),
    (
        'admin.match_slots_set',
        'one slot not fed by an earlier match, no result',
    ): Recipe(act=_set_slots, prepare=_prepare_lineup_change),
    ('timer.resolve_pending_confirmations', 'deadline passed'): Recipe(
        act=_run_timer, prepare=_prepare_pending_confirmation, before_end=True
    ),
}
