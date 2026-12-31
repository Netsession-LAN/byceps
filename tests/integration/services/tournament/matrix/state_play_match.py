"""
Bringing the match of the state tables (match level) into the state of a cell,
by playing the tournament as players and admins would.

A state the target table calls unreachable is written directly: the
match is brought as near as possible (waiting or ready), then its
state is set. The composite states (`completed_successor_played`,
`completed_later_swiss_round_played`) are stored as `completed`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from byceps.services.tournament import (
    match_dispute,
    participant_admin_service,
    result_service,
)
from byceps.services.tournament.blueprints.admin.result_form_ffa import (
    build_ffa_score_and_ranking,
)
from byceps.services.tournament.blueprints.admin.result_form_helpers import (
    build_flatout2_score_and_ranking,
)
from byceps.services.tournament.models import (
    MatchState,
    ParticipantDisqualification,
)
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_WINNER_CAN_REPORT,
)

from tests.helpers import generate_token

from .state_world_match import (
    REPORT_MODES,
    MatchWorld,
    build_world,
    generate,
    write_match,
    write_slot,
)


STAFF_COMMENT = 'Decision of the tournament staff'
STORED_STATES = {
    'completed_successor_played': MatchState.completed.value,
    'completed_later_swiss_round_played': MatchState.completed.value,
}
CONFIRMATION_TIME = timedelta(minutes=15)


# --- playing ---------------------------------------------------------------


def duel_score(winner_slot: int) -> dict:
    points = {'1': 1, '2': 1}
    points[str(winner_slot)] = 2
    return {'display': f'{points["1"]}:{points["2"]}', 'slots': points}


def report(world: MatchWorld, match_id, reporter_slot: int, winner_slot: int):
    """A player's report, as the site sends it."""
    user = world.user_in_slot(reporter_slot, match_id)
    return result_service.report_result(
        world.party.id,
        world.tournament.id,
        match_id,
        result_service.ResultSubmission(
            actor_user_id=user.id,
            idempotency_key='p-' + generate_token(),
            winner_slot=winner_slot,
            score=duel_score(winner_slot),
            ranking={},
        ),
    ).unwrap()


def admin_result(world: MatchWorld, match_id, winner_slot: int = 1):
    if world.is_ffa:
        score, ranking = _ffa_score(world, match_id, winner_slot)
    else:
        score, ranking = duel_score(winner_slot), {}
    return result_service.report_result(
        world.party.id,
        world.tournament.id,
        match_id,
        result_service.ResultSubmission(
            actor_user_id=world.admin.id,
            idempotency_key='a-' + generate_token(),
            winner_slot=winner_slot,
            score=score,
            ranking=ranking,
            actor_is_admin_or_referee=True,
            admin_comment=STAFF_COMMENT,
        ),
    )


def ffa_order(world: MatchWorld, match_id, winner_slot: int) -> list[int]:
    """The occupied slots, the winner first."""
    slot_nos = [slot.slot_no for slot in world.occupied(match_id)]
    return [winner_slot] + [no for no in slot_nos if no != winner_slot]


def _ffa_score(world: MatchWorld, match_id, winner_slot: int):
    order = ffa_order(world, match_id, winner_slot)
    if world.family == 'flatout2':
        return build_flatout2_score_and_ranking(
            {no: 10 * (len(order) - index) for index, no in enumerate(order)}
        )
    placements = {no: index + 1 for index, no in enumerate(order)}
    return build_ffa_score_and_ranking(placements, dict.fromkeys(order, 0), [])


def complete(world: MatchWorld, match_id, winner_slot: int = 1) -> None:
    """Play the match to its end the way its report mode wants."""
    mode = REPORT_MODES[world.mode]
    if world.is_ffa or world.mode == 'admin_only':
        admin_result(world, match_id, winner_slot).unwrap()
    elif world.mode == 'both_confirm':
        report(world, match_id, 1, winner_slot)
        report(world, match_id, 2, winner_slot)
    else:
        winner_reports = mode == RESULT_REPORT_MODE_WINNER_CAN_REPORT
        reporter = winner_slot if winner_reports else 3 - winner_slot
        report(world, match_id, reporter, winner_slot)
    state = world.match(match_id).state
    assert state == MatchState.completed.value, state


def disqualify(world: MatchWorld, participant_id) -> None:
    participant_admin_service.disqualify_participant(
        world.party.id,
        world.tournament.id,
        participant_id,
        world.admin,
        ParticipantDisqualification(
            reason_code='no_show', comment='Did not show up'
        ),
    ).unwrap()
    world.dropped_id = participant_id


def open_dispute(world: MatchWorld, match_id) -> None:
    match_dispute.open_match_dispute(
        world.party.id,
        world.tournament.id,
        match_id,
        world.admin,
        match_dispute.MatchDispute(
            reason_code='other', comment='Player reports a rule violation'
        ),
    ).unwrap()


# --- the states ------------------------------------------------------------


def _first_ready(matches: list):
    return next(m for m in matches if m.state == MatchState.ready.value)


def _ready(env, family: str, mode: str) -> MatchWorld:
    world = build_world(env, family, mode)
    world.target_id = _first_ready(generate(world)).id
    return world


def _pending(env, family: str, mode: str) -> MatchWorld:
    """A match that waits for (one of) its participants: the final
    after one semifinal or heat, the second Swiss round, an empty
    FlatOut 2 race. Table stages have no such match (byes are completed
    at once); there the second participant is taken out of a
    ready match directly."""
    if family == 'table':
        world = _ready(env, family, mode)
        write_slot(world.target_id, 2, None)
        write_match(world.target_id, state=MatchState.pending.value)
        return world
    world = build_world(env, family, mode)
    matches = generate(world, sizes=[4, 0] if family == 'flatout2' else None)
    if family in {'ko', 'ffa'}:
        complete(world, matches[0].id)
        world.target_id = matches[-1].id  # the final
    elif family == 'swiss':
        world.target_id = next(m.id for m in matches if m.round_no == 2)
    else:
        world.target_id = matches[-1].id
    return world


def _pending_confirmation(env, family: str, mode: str) -> MatchWorld:
    world = _ready(env, family, mode)
    report(world, world.target_id, 1, 1)
    return world


def _needs_admin_review(env, family: str, mode: str) -> MatchWorld:
    """Conflicting reports where both sides confirm, otherwise a
    participant of the match disqualified."""
    world = _ready(env, family, mode)
    if mode == 'both_confirm' and not world.is_ffa:
        report(world, world.target_id, 1, 1)
        report(world, world.target_id, 2, 2)
    else:
        disqualify(world, world.occupied()[-1].participant_id)
    return world


def _completed(env, family: str, mode: str) -> MatchWorld:
    world = _ready(env, family, mode)
    complete(world, world.target_id)
    return world


def _successor_played(env, family: str, mode: str) -> MatchWorld:
    if family == 'flatout2':
        return _flatout2_successor_played(env, mode)
    world = build_world(env, family, mode)
    matches = generate(world)
    world.target_id = matches[0].id
    for match in matches:  # the first round, then the final
        complete(world, match.id)
    return world


def _flatout2_successor_played(env, mode: str) -> MatchWorld:
    """The race of the first stage, and the race of its best in the
    second stage, both played."""
    world = build_world(env, 'flatout2', mode, stages=2)
    world.target_id = generate(world)[0].id
    complete(world, world.target_id)
    (successor,) = generate(world, 1)
    complete(world, successor.id)
    return world


def _later_swiss_round_played(env, family: str, mode: str) -> MatchWorld:
    world = build_world(env, family, mode)
    matches = generate(world)
    world.target_id = matches[0].id
    for round_no in (1, 2):
        for match in world.matches():
            if match.round_no == round_no:
                complete(world, match.id)
    return world


def _disputed(env, family: str, mode: str) -> MatchWorld:
    world = _ready(env, family, mode)
    open_dispute(world, world.target_id)
    return world


REACHING = {
    'pending': _pending,
    'ready': _ready,
    'pending_confirmation': _pending_confirmation,
    'needs_admin_review': _needs_admin_review,
    'completed': _completed,
    'completed_successor_played': _successor_played,
    'completed_later_swiss_round_played': _later_swiss_round_played,
    'disputed': _disputed,
}


def reach(env, state: str, mode: str, family: str) -> MatchWorld:
    return REACHING[state](env, family, mode)


def write_state(env, state: str, mode: str, family: str) -> MatchWorld:
    """For an unreachable cell: the nearest match, its state written."""
    if state == 'pending':
        return _pending(env, family, mode)
    world = _ready(env, family, mode)
    if state != 'ready':
        values = {'state': STORED_STATES.get(state, state)}
        if state == 'pending_confirmation':
            values['confirmation_deadline_at'] = (
                datetime.utcnow() + CONFIRMATION_TIME
            )
        write_match(world.target_id, **values)
    return world
