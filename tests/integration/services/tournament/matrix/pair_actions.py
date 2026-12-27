"""
The worlds and actions of the concurrent pairs: every action of a
world, run together with every other one and with itself.

-   `draft`: a team tournament open for registration with a stage, team
    `A` (captain `x1`, member `x2`) and team `X` (captain `y1`);
-   `coins`: a solo tournament of another party with coins switched on
    (ten per ticket, three per registration), `x1` and `x2` registered;
    taking all but two coins from the newcomer and registering them
    exclude each other;
-   `live`: a solo duel of `x1` against `x2` in which `x1` reported a
    win and the opponent's confirmation time is over (the timer would
    send it to admin review).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import (
    coin_service,
    confirmation_timeout,
    match_dispute,
    match_generation,
    participant_admin_service,
    registration_service,
    result_deletion,
    result_service,
    stage_reset,
    stage_service,
    team_captain_service,
    team_invite_service,
    tournament_admin_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import (
    ParticipantDisqualification,
    ParticipantStatus,
    RegistrationMode,
    StageType,
)

from tests.helpers import generate_token

from .determinism import frozen_clock
from .permission_world import create_tournament, invite_code, match_of


@dataclass(frozen=True, kw_only=True)
class PairWorld:
    tournament: Any
    actions: dict[str, Callable[[], Any]]
    # more of the end state to compare, beyond the tournament's rows
    extra_state: Callable[[], dict] = dict


def _stage(env, tournament, settings: dict | None = None):
    return stage_service.create_stage(
        env.site_party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Stage ' + generate_token(4),
            settings=settings or {},
        ),
        env.cast.admin,
    ).unwrap()


# --- draft ------------------------------------------------------------------------


def build_draft(env) -> PairWorld:
    party_id, admin, players = (
        env.site_party.id,
        env.cast.admin,
        env.cast.players,
    )
    tournament = create_tournament(env.site_party, admin, RegistrationMode.team)
    _stage(env, tournament)
    team_a = team_captain_service.create_team_for_captain(
        party_id, tournament.id, players['x1'], 'A ' + generate_token(4)
    ).unwrap()
    team_invite_service.join_team_by_invite_code(
        party_id, tournament.id, invite_code(team_a.id), players['x2']
    ).unwrap()
    team_x = team_captain_service.create_team_for_captain(
        party_id, tournament.id, players['y1'], 'X ' + generate_token(4)
    ).unwrap()
    code_a, tid = invite_code(team_a.id), tournament.id
    referee = env.cast.roles['referee_not_participating']
    actions = {
        'register_team': lambda: team_captain_service.create_team_for_captain(
            party_id, tid, players['f2'], 'N ' + generate_token(4)
        ),
        'join_team': lambda: team_invite_service.join_team_by_invite_code(
            party_id, tid, code_a, players['y2']
        ),
        'leave_team': lambda: registration_service.deregister_user(
            party_id, tid, players['x2']
        ),
        'deregister_team': lambda: registration_service.deregister_user(
            party_id, tid, players['y1']
        ),
        'remove_team': lambda: participant_admin_service.remove_participant_by_admin(
            party_id, tid, team_x.id, admin, comment='Removed'
        ),
        'team_ready': lambda: participant_admin_service.set_participant_status(
            party_id, tid, team_a.id, ParticipantStatus.ready, admin
        ),
        'new_invite_code': lambda: (
            team_invite_service.regenerate_team_invite_code_for_manager(
                party_id, tid, team_a.id, players['x1']
            )
        ),
        'set_referees': lambda: tournament_admin_service.set_tournament_admin_user_ids(
            party_id, tid, {referee.id}, admin
        ),
        'add_stage': lambda: _stage(env, tournament),
        'publish': lambda: tournament_lifecycle_service.publish_tournament(
            party_id, tid, admin
        ),
    }  # fmt: skip
    return PairWorld(tournament=tournament, actions=actions)


# --- coins ----------------------------------------------------------------------------


COINS_PER_TICKET = 10
COIN_COST = 3


def build_coins(env) -> PairWorld:
    party, admin, players = env.parties[0], env.cast.admin, env.cast.players
    coin_service.configure_coin_settings(
        party.id,
        admin,
        enabled=True,
        default_coin_amount=COINS_PER_TICKET,
        ticket_category_coin_amounts={},
    ).unwrap()
    tournament = create_tournament(party, admin, RegistrationMode.solo)
    db.session.execute(
        update(DbTournament)
        .filter_by(id=tournament.id)
        .values(coin_cost=COIN_COST)
    )
    db.session.commit()
    tid, newcomer = tournament.id, players['newcomer']
    for user in (players['x1'], players['x2'], newcomer):
        _top_up(party.id, user, admin)
    ids = [
        registration_service.register_user(party.id, tid, p).unwrap().id
        for p in (players['x1'], players['x2'])
    ]
    actions = {
        'deregister': lambda: registration_service.deregister_user(
            party.id, tid, players['x1']
        ),
        'remove': lambda: participant_admin_service.remove_participant_by_admin(
            party.id, tid, ids[0], admin, comment='Removed'
        ),
        'cancel': lambda: tournament_lifecycle_service.cancel_tournament(
            party.id, tid, admin
        ),
        'register': lambda: registration_service.register_user(
            party.id, tid, newcomer
        ),
        'take_coins': lambda: coin_service.adjust_user_coins(
            party.id, newcomer.id, COIN_COST - COINS_PER_TICKET - 1, 'Taken', admin
        ),
    }  # fmt: skip
    users = {'x1': players['x1'], 'x2': players['x2'], 'newcomer': newcomer}
    return PairWorld(
        tournament=tournament,
        actions=actions,
        extra_state=lambda: {
            'available_coins': {
                name: coin_service.get_user_coin_balance(
                    party.id, user.id
                ).available_coins
                for name, user in users.items()
            }
        },
    )


def _top_up(party_id, user, admin) -> None:
    """Bring the user's coins back to the amount of a ticket (earlier
    worlds spent some)."""
    available = coin_service.get_user_coin_balance(
        party_id, user.id
    ).available_coins
    if available != COINS_PER_TICKET:
        coin_service.adjust_user_coins(
            party_id, user.id, COINS_PER_TICKET - available, 'Top up', admin
        ).unwrap()


# --- live ---------------------------------------------------------------------------


CONFIRMATION_TIME = timedelta(minutes=15)


def _report(env, tournament, match, user, winner_slot: int, **admin):
    points = {'1': 1, '2': 1}
    points[str(winner_slot)] = 2
    return result_service.report_result(
        env.site_party.id,
        tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=user.id,
            idempotency_key='p-' + generate_token(),
            winner_slot=winner_slot,
            score={'display': f'{points["1"]}:{points["2"]}', 'slots': points},
            **admin,
        ),
    )


def build_live(env) -> PairWorld:
    party_id, admin, players = (
        env.site_party.id,
        env.cast.admin,
        env.cast.players,
    )
    tournament = create_tournament(env.site_party, admin, RegistrationMode.solo)
    ids = [
        registration_service.register_user(party_id, tournament.id, p)
        .unwrap()
        .id
        for p in (players['x1'], players['x2'])
    ]
    stage = _stage(env, tournament, {'result_report_mode': 'both_must_confirm'})
    tournament_lifecycle_service.publish_tournament(
        party_id, tournament.id, admin
    ).unwrap()
    match_generation.generate_stage_matches(
        party_id, tournament.id, stage.id, admin
    ).unwrap()
    match = match_of(env.site_party, tournament, ids[0])
    slot = _slot_no(match.id, ids[0])
    reported_at = datetime.utcnow() - CONFIRMATION_TIME - timedelta(minutes=1)
    with frozen_clock(reported_at):
        _report(env, tournament, match, players['x1'], slot).unwrap()
    tid, other = tournament.id, 3 - slot
    actions = {
        'confirm': lambda: _report(env, tournament, match, players['x2'], slot),
        'counter_report': lambda: _report(
            env, tournament, match, players['x2'], other
        ),
        'timer': confirmation_timeout.resolve_pending_confirmations,
        'admin_result': lambda: _report(
            env, tournament, match, admin, other,
            actor_is_admin_or_referee=True, admin_comment='Decided',
            reason_code='admin_override',
        ),
        'delete_result': lambda: result_deletion.delete_match_result_by_admin(
            party_id, tid, match.id, admin
        ),
        'open_dispute': lambda: match_dispute.open_match_dispute(
            party_id, tid, match.id, admin,
            match_dispute.MatchDispute(reason_code='other', comment='Check'),
        ),
        'disqualify': lambda: participant_admin_service.disqualify_participant(
            party_id, tid, ids[1], admin,
            ParticipantDisqualification(reason_code='rules_violation', comment='Out'),
        ),
        'reset_stage': lambda: stage_reset.reset_stage(
            party_id, tid, stage.id, admin
        ),
        'cancel': lambda: tournament_lifecycle_service.cancel_tournament(
            party_id, tid, admin
        ),
    }  # fmt: skip
    return PairWorld(tournament=tournament, actions=actions)


def _slot_no(match_id, participant_id) -> int:
    from byceps.services.tournament import match_queries

    slots = match_queries.get_match_slots({match_id})[match_id]
    return next(s.slot_no for s in slots if s.participant_id == participant_id)


WORLDS: dict[str, Callable[[Any], PairWorld]] = {
    'coins': build_coins,
    'draft': build_draft,
    'live': build_live,
}
ACTIONS = {
    'coins': ('deregister', 'remove', 'cancel', 'register', 'take_coins'),
    'draft': (
        'register_team', 'join_team', 'leave_team', 'deregister_team',
        'remove_team', 'team_ready', 'new_invite_code', 'set_referees',
        'add_stage', 'publish',
    ),
    'live': (
        'confirm', 'counter_report', 'timer', 'admin_result', 'delete_result',
        'open_dispute', 'disqualify', 'reset_stage', 'cancel',
    ),
}  # fmt: skip


def pairs() -> list[tuple[str, str, str]]:
    """(world, action, action) – every pair, and every action twice."""
    return [
        (world, first, second)
        for world, names in ACTIONS.items()
        for index, first in enumerate(names)
        for second in names[index:]
    ]
