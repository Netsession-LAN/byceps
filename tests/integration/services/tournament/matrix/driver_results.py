"""
Lifecycle driver, part 4: reporting results, and the courses a match
can take (agreed, walkover, conflicting reports, missed confirmation,
dispute, result deleted and entered again).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    confirmation_timeout,
    match_dispute,
    result_deletion,
    result_service,
)
from byceps.services.tournament.blueprints.admin.result_form_ffa import (
    build_ffa_score_and_ranking,
)
from byceps.services.tournament.blueprints.admin.result_form_helpers import (
    build_flatout2_score_and_ranking,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import (
    MatchState,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.result_report_mode import (
    get_stage_result_report_mode,
    RESULT_REPORT_MODE_ADMIN_ONLY,
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
    RESULT_REPORT_MODE_LOSER_CAN_REPORT,
    RESULT_REPORT_MODE_WINNER_CAN_REPORT,
)

from tests.helpers import generate_token

from .cases import AGREE, CONFLICT, DEADLINE, DISPUTE, REDO, WALKOVER
from .driver_patterns import finishing_order
from .world import World


class MatchContext:
    """A match to play: its stage and occupied slots."""

    def __init__(self, world: World, match, stage, slots) -> None:
        self.world = world
        self.match = match
        self.stage = stage
        self.slots = sorted(
            (slot for slot in slots if slot.participant_id is not None),
            key=lambda slot: slot.slot_no,
        )
        self.report_mode = get_stage_result_report_mode(stage.settings)
        # The slots in the order the match ends (winner first).
        self.finish = finishing_order(world, match, stage, self.slots)

    @property
    def is_ffa(self) -> bool:
        return self.world.case.core.mode == TournamentMode.ffa

    def manager_id(self, slot_no: int):
        slot = next(s for s in self.slots if s.slot_no == slot_no)
        return self.world.entrant_by_participant_id(
            slot.participant_id
        ).manager.id

    def state(self) -> str:
        db.session.expire_all()
        return db.session.get(DbTournamentMatch, self.match.id).state


def course_applies(context: MatchContext, course: str) -> bool:
    if len(context.slots) < 2:
        return False
    if course in {CONFLICT, DEADLINE}:
        return (
            not context.is_ffa
            and context.report_mode == RESULT_REPORT_MODE_BOTH_MUST_CONFIRM
        )
    if course == WALKOVER:
        return not context.is_ffa  # not available in free-for-all
    return True


def play(context: MatchContext, course: str) -> None:
    {
        AGREE: _agree,
        WALKOVER: _walkover,
        CONFLICT: _conflict,
        DEADLINE: _deadline,
        DISPUTE: _dispute,
        REDO: _redo,
    }[course](context)


def play_around(context: MatchContext, is_dropped) -> None:
    """A match with an entrant who dropped out: the admin gives the
    others the win (walkover in a duel, the dropped entrant last in a
    free-for-all)."""
    staying = [s for s in context.slots if not is_dropped(s.participant_id)]
    if not staying:
        return
    if context.is_ffa:
        dropped = [s for s in context.slots if is_dropped(s.participant_id)]
        context.slots = staying + dropped
        _report_admin(context, winner_slot=staying[0].slot_no)
        _expect_state(context, 'dropout decided', MatchState.completed)
    else:
        _walkover(context, winner_slot=staying[0].slot_no)


def decide_alone(context: MatchContext) -> None:
    """The opponent dropped out before the match was played: the admin
    gives the one left the win with one click."""
    _walkover(context, winner_slot=context.slots[0].slot_no)


# --- courses ----------------------------------------------------------


def _agree(context: MatchContext) -> None:
    mode = context.report_mode
    winner, loser = (slot.slot_no for slot in context.finish[:2])
    if context.is_ffa:
        context.slots = list(context.finish)
        _report_admin(context, winner_slot=winner)
    elif mode == RESULT_REPORT_MODE_ADMIN_ONLY:
        _report_admin(context, winner_slot=winner)
    elif mode == RESULT_REPORT_MODE_WINNER_CAN_REPORT:
        _report_player(context, reporter_slot=winner, winner_slot=winner)
    elif mode == RESULT_REPORT_MODE_LOSER_CAN_REPORT:
        _report_player(context, reporter_slot=loser, winner_slot=winner)
    else:
        _report_player(context, reporter_slot=winner, winner_slot=winner)
        _report_player(context, reporter_slot=loser, winner_slot=winner)
    _expect_state(context, 'agreed', MatchState.completed)


def _walkover(context: MatchContext, *, winner_slot: int = 1) -> None:
    result = result_service.apply_walkover_result(
        context.world.party_id,
        context.world.tournament_id,
        context.match.id,
        context.world.env.admin,
        result_service.WalkoverSubmission(
            winner_slot=winner_slot,
            idempotency_key='wo-' + generate_token(),
            comment='Opponent did not show up',
        ),
    )
    _note(context, 'walkover', result)
    _expect_state(context, 'walkover', MatchState.completed)


def _conflict(context: MatchContext) -> None:
    _report_player(context, reporter_slot=1, winner_slot=1)
    _report_player(context, reporter_slot=2, winner_slot=2)
    _expect_state(context, 'conflict', MatchState.needs_admin_review)
    _report_admin(context, winner_slot=1)
    _expect_state(context, 'conflict decided', MatchState.completed)


def _deadline(context: MatchContext) -> None:
    _report_player(context, reporter_slot=1, winner_slot=1)
    _expect_state(context, 'one report', MatchState.pending_confirmation)
    db_match = db.session.get(DbTournamentMatch, context.match.id)
    db_match.confirmation_deadline_at = datetime.utcnow() - timedelta(minutes=1)
    db.session.commit()
    confirmation_timeout.resolve_pending_confirmations()
    _expect_state(context, 'deadline passed', MatchState.needs_admin_review)
    _report_admin(context, winner_slot=1)
    _expect_state(context, 'deadline decided', MatchState.completed)


def _dispute(context: MatchContext) -> None:
    if context.report_mode == RESULT_REPORT_MODE_BOTH_MUST_CONFIRM and not (
        context.is_ffa
    ):
        _report_player(context, reporter_slot=1, winner_slot=1)
    result = match_dispute.open_match_dispute(
        context.world.party_id,
        context.world.tournament_id,
        context.match.id,
        context.world.env.admin,
        match_dispute.MatchDispute(
            reason_code='other', comment='Player reports a rule violation'
        ),
    )
    _note(context, 'dispute', result)
    _expect_state(context, 'dispute', MatchState.disputed)
    _report_admin(context, winner_slot=1)
    _expect_state(context, 'dispute decided', MatchState.completed)


REDO_WITH_FREE_PLACES = 'redo_with_free_places'


def _redo(context: MatchContext) -> None:
    if len(context.slots) < _slot_count(context):
        context.world.facts.add(REDO_WITH_FREE_PLACES)
    _agree(context)
    result = result_deletion.delete_match_result_by_admin(
        context.world.party_id,
        context.world.tournament_id,
        context.match.id,
        context.world.env.admin,
    )
    if context.stage.type == StageType.swiss and result.is_err():
        # Swiss stages correct a result by reporting another winner
        # (Swiss correction), deleting is refused on purpose.
        context.world.expected_errors.append(
            f'{_where(context)} delete result: {result.unwrap_err()}'
        )
        _correct_swiss(context)
        return
    _note(context, 'delete result', result)
    _expect_state(context, 'result deleted', MatchState.ready)
    _agree(context)


def _correct_swiss(context: MatchContext) -> None:
    """Swiss correction: the admin reports the other winner on the
    completed match, then the first one again (organizing.rst: Swiss
    results are corrected, not deleted)."""
    for winner_slot in (2, 1):
        _report_admin(context, winner_slot=winner_slot)
        _expect_state(
            context, f'corrected to slot {winner_slot}', MatchState.completed
        )


def _slot_count(context: MatchContext) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentMatchSlot)
        .filter(DbTournamentMatchSlot.match_id == context.match.id)
    )


# --- reports ----------------------------------------------------------


def _report_player(context: MatchContext, *, reporter_slot, winner_slot):
    result = result_service.report_result(
        context.world.party_id,
        context.world.tournament_id,
        context.match.id,
        result_service.ResultSubmission(
            actor_user_id=context.manager_id(reporter_slot),
            idempotency_key='p-' + generate_token(),
            winner_slot=winner_slot,
            score=_duel_score(winner_slot),
        ),
    )
    _note(context, f'report by slot {reporter_slot}', result)


def _report_admin(context: MatchContext, *, winner_slot: int) -> None:
    if context.is_ffa:
        winner_slot = context.slots[0].slot_no
    score, ranking = _score_and_ranking(context, winner_slot)
    result = result_service.report_result(
        context.world.party_id,
        context.world.tournament_id,
        context.match.id,
        result_service.ResultSubmission(
            actor_user_id=context.world.env.admin.id,
            idempotency_key='a-' + generate_token(),
            winner_slot=winner_slot,
            score=score,
            ranking=ranking,
            actor_is_admin_or_referee=True,
            admin_comment='Decision of the tournament staff',
        ),
    )
    _note(context, 'admin report', result)


def _score_and_ranking(context: MatchContext, winner_slot: int):
    if not context.is_ffa:
        return _duel_score(winner_slot), None
    slot_nos = [slot.slot_no for slot in context.slots]
    if context.stage.type == StageType.ffa_flatout2_single_elimination:
        points = {
            slot_no: 10 * (len(slot_nos) - index)
            for index, slot_no in enumerate(slot_nos)
        }
        return build_flatout2_score_and_ranking(points)
    placements = {slot_no: index + 1 for index, slot_no in enumerate(slot_nos)}
    kills = dict.fromkeys(slot_nos, 0)
    return build_ffa_score_and_ranking(
        placements, kills, context.stage.settings.get('placement_points')
    )


def _duel_score(winner_slot: int) -> dict:
    points = {'1': 1, '2': 1}
    points[str(winner_slot)] = 2
    return {'display': f'{points["1"]}:{points["2"]}', 'slots': points}


def _note(context: MatchContext, step: str, result) -> None:
    if result.is_err():
        context.world.note_error(
            f'{_where(context)} {step}', result.unwrap_err()
        )


def _expect_state(context: MatchContext, step: str, expected: MatchState):
    actual = context.state()
    if actual != expected.value:
        context.world.note_error(
            f'{_where(context)} {step}',
            f'state {actual}, expected {expected.value}',
        )


def _where(context: MatchContext) -> str:
    match = context.match
    return f'{context.stage.name} R{match.round_no} M{match.match_no}'
