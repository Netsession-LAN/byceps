"""
The actions of the state tables, match level: the request (or timer call) each
row of the target table stands for, sent to the match of the world,
and the effect an allowed action must have.

Who acts: the admin of the cast in the admin app; on the site the
player of the side the variant names (slot 1 reports first, slot 2 is
the other side). A match that waits has no such player in every
family; then a participant of the tournament who does not play it
acts (see the report).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentMatchChatMessage,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import MatchState

from .permission_requests import BASE_URLS, Call
from .state_play_match import STAFF_COMMENT, ffa_order
from .state_requests import (
    Observation,
    StateRequest,
    observe_request,
)
from .state_system_match import observe_timer, recorded_signals
from .state_world_match import MatchWorld


RESCHEDULED_AT = '2027-01-05T20:15'
RESCHEDULED_AT_UTC = datetime(2027, 1, 5, 19, 15)
CHAT_BODY = 'Good luck, have fun'
DISPUTE_REASON = 'score_conflict'
COMPLETED = MatchState.completed.value


def admin_url(world: MatchWorld, path: str = '') -> str:
    return (
        f'{BASE_URLS["admin"]}/tournaments/for_party/{world.party.id}'
        f'/tournaments/{world.tournament.id}/matches/{world.target_id}{path}'
    )


def site_url(world: MatchWorld, path: str) -> str:
    return (
        f'{BASE_URLS["site"]}/tournaments/{world.tournament.slug}'
        f'/matches/{world.target_id}{path}'
    )


def _audited(world: MatchWorld, action: str) -> bool:
    db.session.expire_all()
    return (
        db.session.scalar(
            select(DbTournamentAuditLog.id).filter_by(
                object_id=world.target_id, action=action
            )
        )
        is not None
    )


# --- admin -----------------------------------------------------------------


def new_winner(world: MatchWorld) -> int:
    """Slot 1, or another winner than the stored one (a correction)."""
    occupied = [slot.slot_no for slot in world.occupied()] or [1]
    result = world.result()
    current = result.winner_slot if result is not None else None
    others = [no for no in occupied if no != current]
    return others[0] if others else occupied[0]


def _result_data(world: MatchWorld, winner: int) -> dict:
    data = {'comment': STAFF_COMMENT}
    if not world.is_ffa:
        loser = 3 - winner
        return data | {
            f'slot_{winner}_points': '2',
            f'slot_{loser}_points': '1',
        }
    order = ffa_order(world, world.target_id, winner)
    for index, slot_no in enumerate(order):
        if world.family == 'flatout2':
            data[f'points_slot_{slot_no}'] = str(10 * (len(order) - index))
        else:
            data[f'placement_slot_{slot_no}'] = str(index + 1)
            data[f'kills_slot_{slot_no}'] = '0'
    return data


def _advanced(world: MatchWorld, winner: int) -> bool:
    """The winner stands in the following match, if there is one."""
    slots = {slot.slot_no: slot for slot in world.slots()}
    following = list(
        db.session.scalars(
            select(DbTournamentMatchSlot).filter_by(
                source_match_slot_id=slots[1].id
            )
        )
    )
    return not following or any(
        slot.participant_id == slots[winner].participant_id
        for slot in following
    )


def set_result(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    winner = new_winner(world)

    def effect(world):
        result = world.result()
        if result is None or result.winner_slot != winner:
            return False
        if 'correction with comment' in row['expectation']:
            return result.confirmation_comment == STAFF_COMMENT
        if 'Swiss' in row['expectation']:
            return True
        return (
            world.match().state == COMPLETED
            and _advanced(world, winner)
            and _audited(world, 'result_reported')
            and 'match-completed' in sent
        )

    return _admin(world, '/result', _result_data(world, winner), effect)


def walkover_winner(world: MatchWorld) -> int:
    staying = [
        slot.slot_no
        for slot in world.occupied()
        if slot.participant_id != world.dropped_id
    ]
    return staying[0] if staying else 1


def set_walkover(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    data = {
        'winner_slot': str(walkover_winner(world)),
        'comment': 'Opponent did not show up',
    }

    def effect(world):
        result = world.result()
        return (
            world.match().state == COMPLETED
            and result is not None
            and bool(result.score_json.get('walkover'))
        )

    return _admin(world, '/walkover', data, effect)


def delete_result(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    def effect(world):
        return (
            world.result() is None
            and world.match().state == MatchState.ready.value
        )

    return _admin(world, '/result/delete', {}, effect)


def dispute(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    data = {'reason_code': DISPUTE_REASON, 'comment': 'Lag'}

    def effect(world):
        match = world.match()
        return (
            match.state == MatchState.disputed.value
            and match.dispute_reason_code == DISPUTE_REASON
            and match.dispute_comment == 'Lag'
        )

    return _admin(world, '/dispute', data, effect)


def reschedule(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    data = {'scheduled_at': RESCHEDULED_AT, 'comment': 'Server down'}

    def effect(world):
        return (
            world.match().scheduled_at == RESCHEDULED_AT_UTC
            and 'match-rescheduled' in sent
        )

    return _admin(world, '/reschedule', data, effect)


def set_slot(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    data = {'participant_id': str(_outsider_id(world)), 'comment': 'Swap'}
    return _admin(world, '/slots/1', data, None)


def _outsider_id(world: MatchWorld):
    """A participant who does not play the match; the last one if all
    of them play it (a FlatOut 2 race)."""
    playing = {slot.participant_id for slot in world.occupied()}
    others = [pid for pid in world.users if pid not in playing]
    return others[0] if others else list(world.users)[-1]


def set_host(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    staying = [
        slot.participant_id
        for slot in world.occupied()
        if slot.participant_id != world.dropped_id
    ]
    host_id = staying[-1] if staying else _outsider_id(world)
    # The host is announced only for a race that can be played.
    announced = world.match().state == 'ready'

    def effect(world):
        settings = world.match().settings_json or {}
        return settings.get('host_participant_id') == str(host_id) and (
            ('flatout2-match-host-assigned' in sent) == announced
        )

    return _admin(world, '/host', {'host_participant_id': str(host_id)}, effect)


def _admin(world, path: str, data: dict, effect) -> StateRequest:
    return StateRequest(
        app='admin',
        user=world.admin,
        call=Call(method='POST', url=admin_url(world, path), data=data),
        effect=effect,
    )


# --- site ------------------------------------------------------------------


def acting_player(world: MatchWorld, slot_no: int):
    return world.user_in_slot(slot_no) or world.outsider()


def report_result(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    variant = row['variant']
    reporter = 2 if variant.startswith('other side') else 1
    winner = reporter if 'own win' in variant else 3 - reporter
    stored = world.result()
    agreed = stored is not None and stored.winner_slot == winner
    data = {
        'slot_1_points': '2' if winner == 1 else '1',
        'slot_2_points': '1' if winner == 1 else '2',
    }

    def effect(world):
        match = world.match()
        expectation = row['expectation']
        # A new report, or the own waiting one replaced: it waits
        # again, with a deadline that starts anew.
        if expectation.startswith(('pending_confirmation', 'own waiting')):
            left = match.confirmation_deadline_at - datetime.utcnow()
            return (
                match.state == MatchState.pending_confirmation.value
                and timedelta(minutes=14) < left <= timedelta(minutes=15)
                and 'match-result-reported' in sent
            )
        if expectation.startswith('same result'):
            wanted = COMPLETED if agreed else 'needs_admin_review'
            return match.state == wanted
        return match.state == COMPLETED

    return StateRequest(
        app='site',
        user=acting_player(world, reporter),
        call=Call(method='POST', url=site_url(world, '/report'), data=data),
        effect=effect,
    )


def post_chat(world: MatchWorld, row: dict, sent: list) -> StateRequest:
    def effect(world):
        db.session.expire_all()
        return (
            db.session.scalar(
                select(DbTournamentMatchChatMessage.id).filter_by(
                    match_id=world.target_id, body=CHAT_BODY
                )
            )
            is not None
        )

    return StateRequest(
        app='site',
        user=acting_player(world, 1),
        call=Call(
            method='POST',
            url=site_url(world, '/chat'),
            data={'body': CHAT_BODY},
        ),
        effect=effect,
    )


REQUESTS = {
    'admin.match_set_result': set_result,
    'admin.match_set_walkover': set_walkover,
    'admin.match_delete_result': delete_result,
    'admin.match_dispute': dispute,
    'admin.match_reschedule': reschedule,
    'admin.match_slot_set': set_slot,
    'admin.match_host_set': set_host,
    'site.report_match_result': report_result,
    'site.post_match_chat': post_chat,
}


def observe_action(env, row: dict, world: MatchWorld) -> Observation:
    if row['action'].startswith('timer.'):
        return observe_timer(world, row)
    with recorded_signals() as sent:
        request = REQUESTS[row['action']](world, row, sent)
        return observe_request(env, request, world)
