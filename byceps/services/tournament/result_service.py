"""
byceps.services.tournament.result_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Reporting match results (by players or admins) and walkovers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from flask_babel import gettext
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Ok, Result

from . import (
    builder_auto_generation,  # Load to connect to signal.  # noqa: F401
    domain_service,
)
from .dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentStage,
)
from .match_tags import to_match_ref
from .models import (
    MatchID,
    MatchResult,
    MatchState,
    Stage,
    Tournament,
    TournamentID,
    TournamentStatus,
)
from .result_report_mode import (
    determine_post_report_state as _determine_post_report_state,
    get_stage_result_report_mode as _get_stage_result_report_mode,
    validate_actor_matches_report_mode as _validate_actor_matches_report_mode,
)
from .result_reporting import (
    advance_after_completion,
    apply_match_state,
    check_duel_slots_occupied,
    find_result_of_repeated_report,
    get_walkover_error,
    is_conflicting_duel_report,
    load_match_sides,
    MatchSides,
    ResultReport,
    store_receipt_and_audit,
    store_reported_result,
    validate_report_allowed,
)
from .result_checks import get_result_refusal, ResultToCheck
from .service_helpers import (
    db_match_result_to_model,
    db_stage_to_model,
    db_tournament_to_model,
)
from .signals import match_completed, match_result_reported, stage_completed
from .stage_completion import (
    announce_committed_stage_completions,
    CompletedStage,
    note_completed_stage,
)
from .stage_service_queries import is_stage_fully_completed
from .tournament_situation import (
    check_action,
    lock_match_of_tournament,
    TournamentAction,
)


log = structlog.get_logger()


@dataclass(frozen=True, kw_only=True)
class ResultSubmission:
    """What a player or admin submits as the result of a match."""

    actor_user_id: UserID
    idempotency_key: str
    winner_slot: int | None
    score: dict[str, Any] | None = None
    ranking: dict[str, Any] | None = None
    actor_is_admin_or_referee: bool = False
    admin_comment: str | None = None
    reason_code: str | None = None
    correlation_id: str | None = None


@dataclass(frozen=True, kw_only=True)
class WalkoverSubmission:
    """An admin's decision that a match is won by walkover."""

    winner_slot: int
    idempotency_key: str
    comment: str
    correlation_id: str | None = None


@dataclass(frozen=True, kw_only=True)
class _ReportTarget:
    db_tournament: DbTournament
    tournament: Tournament
    db_match: DbTournamentMatch
    stage: Stage


def report_result(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    submission: ResultSubmission,
) -> Result[MatchResult, str]:
    report = _build_result_report(submission)

    lock_result = lock_match_of_tournament(party_id, tournament_id, match_id)
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament, db_match = lock_result.unwrap()

    repeated = find_result_of_repeated_report(match_id, report.idempotency_key)
    if repeated is not None:
        return repeated

    target_result = _build_report_target(db_tournament, db_match, report)
    if target_result.is_err():
        return Err(target_result.unwrap_err())
    target = target_result.unwrap()

    check_result = _check_report_permitted(
        target.tournament, db_match, target.stage, match_id, report
    )
    if check_result.is_err():
        return Err(check_result.unwrap_err())
    sides, report_mode = check_result.unwrap()

    return _apply_report(target, sides, report, report_mode)


def _build_report_target(
    db_tournament: DbTournament,
    db_match: DbTournamentMatch,
    report: ResultReport,
) -> Result[_ReportTarget, str]:
    situation = _check_situation(db_tournament, db_match, report)
    if situation.is_err():
        return Err(situation.unwrap_err())

    db_stage = db.session.get(DbTournamentStage, db_match.stage_id)
    if db_stage is None:
        return Err(gettext('Unknown stage.'))

    return Ok(
        _ReportTarget(
            db_tournament=db_tournament,
            tournament=db_tournament_to_model(db_tournament),
            db_match=db_match,
            stage=db_stage_to_model(db_stage),
        )
    )


def _build_result_report(submission: ResultSubmission) -> ResultReport:
    return ResultReport(
        actor_user_id=submission.actor_user_id,
        idempotency_key=submission.idempotency_key,
        winner_slot=submission.winner_slot,
        score_data=submission.score or {},
        ranking_data=submission.ranking or {},
        by_admin=submission.actor_is_admin_or_referee,
        admin_comment=submission.admin_comment,
        reason_code=submission.reason_code,
        correlation_id=submission.correlation_id,
    )


def _check_situation(
    db_tournament: DbTournament,
    db_match: DbTournamentMatch,
    report: ResultReport,
) -> Result[None, str]:
    """Check, with tournament and match locked, that the tournament's
    situation allows the report; a second report, a dispute or the
    timer on the same match waits and then sees what this one has
    written."""
    action = _get_report_action(report, db_match)
    return check_action(TournamentStatus(db_tournament.status), action)


def _get_report_action(
    report: ResultReport, db_match: DbTournamentMatch
) -> TournamentAction:
    if not report.by_admin:
        return TournamentAction.report_result
    if report.reason_code == 'walkover':
        return TournamentAction.set_walkover
    if db_match.state == MatchState.completed.value:
        return TournamentAction.correct_result
    return TournamentAction.enter_result


def _check_report_permitted(
    tournament, db_match, stage, match_id: MatchID, report: ResultReport
) -> Result[tuple[MatchSides, Any], str]:
    """Check that the actor may report this result now; return the match
    sides and the stage's report mode."""
    not_allowed = validate_report_allowed(
        tournament, db_match, stage, actor_is_admin_or_referee=report.by_admin
    ) or get_walkover_error(tournament, db_match, report)
    if not_allowed:
        return Err(not_allowed)

    actor_user_id = report.actor_user_id
    sides = load_match_sides(match_id)
    empty_slot_error = check_duel_slots_occupied(tournament, sides, report)
    if empty_slot_error is not None:
        return Err(empty_slot_error)
    if not domain_service.can_actor_report_match_result(
        tournament.mode,
        report.by_admin,
        actor_user_id in sides.manager_user_ids(),
    ):
        return Err(
            gettext('You are not allowed to report a result for this match.')
        )

    report_mode = _get_stage_result_report_mode(stage.settings)
    report_mode_error = _validate_actor_matches_report_mode(
        tournament.mode,
        report_mode,
        actor_is_admin_or_referee=report.by_admin,
        actor_slot_no=sides.slot_no_managed_by(actor_user_id),
        winner_slot=report.winner_slot,
    ) or _get_result_refusal(tournament, db_match, stage, report)
    if report_mode_error is not None:
        return Err(report_mode_error)

    return Ok((sides, report_mode))


def _get_result_refusal(
    tournament, db_match, stage, report: ResultReport
) -> str | None:
    """Return why an extension refuses the result, if so."""
    return get_result_refusal(
        ResultToCheck(
            tournament=tournament,
            stage=stage,
            match=to_match_ref(db_match),
            winner_slot=report.winner_slot,
            score=report.score_data,
            by_admin=report.by_admin,
        )
    )


def _apply_report(
    target: _ReportTarget,
    sides: MatchSides,
    report: ResultReport,
    report_mode: Any,
) -> Result[MatchResult, str]:
    """Store the (validated) report, update the match and announce it."""
    tournament = target.tournament
    db_match = target.db_match
    stage = target.stage
    now = datetime.utcnow()
    store_result = store_reported_result(db_match.id, report, now)
    if store_result.is_err():
        return Err(store_result.unwrap_err())
    db_result, reports_agree = store_result.unwrap()

    new_state = _determine_post_report_state(
        tournament.mode,
        report_mode,
        actor_is_admin_or_referee=report.by_admin,
        reports_agree=reports_agree,
        conflicting_duel_reports=is_conflicting_duel_report(
            tournament, db_result, report, reports_agree
        ),
    )
    apply_match_state(db_match, db_result, new_state, report, now)
    store_receipt_and_audit(db_match.id, report, db_result, new_state, now)

    completed = new_state == MatchState.completed
    if completed:
        advance_after_completion(
            tournament.id, stage, db_match.id, sides, report.winner_slot
        )

    match_result_reported.send(
        None,
        db_match=db_match,
        stage=stage,
        actor_user_id=report.actor_user_id,
    )
    if completed:
        announce_match_completion(
            target.db_tournament, db_match, stage, sides, report
        )
    db.session.commit()
    announce_committed_stage_completions()

    _log_result_reported(target, report, new_state)
    return Ok(db_match_result_to_model(db_result))


def _log_result_reported(
    target: _ReportTarget, report: ResultReport, new_state: MatchState
) -> None:
    log.info(
        'tournament.result_reported',
        tournament_id=str(target.tournament.id),
        stage_id=str(target.stage.id),
        match_id=str(target.db_match.id),
        actor_user_id=str(report.actor_user_id),
        correlation_id=report.correlation_id,
        state=new_state.value,
    )


def announce_match_completion(
    db_tournament, db_match, stage, sides: MatchSides, report: ResultReport
) -> None:
    """Announce the completed match and, if it was the last one, the
    completed stage."""
    match_completed.send(
        None,
        db_match=db_match,
        stage=stage,
        sides=sides,
        report=report,
    )
    if is_stage_fully_completed(db_tournament.id, stage.id):
        stage_completed.send(
            None,
            party_id=db_tournament.party_id,
            tournament_id=db_tournament.id,
            stage_id=stage.id,
            correlation_id=report.correlation_id,
        )
        note_completed_stage(
            CompletedStage(
                party_id=db_tournament.party_id,
                tournament_id=db_tournament.id,
                stage_id=stage.id,
                correlation_id=report.correlation_id,
            )
        )


def apply_walkover_result(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    initiator: User,
    walkover: WalkoverSubmission,
) -> Result[MatchResult, str]:
    comment = walkover.comment.strip()
    if not comment:
        return Err(gettext('Please enter a comment.'))

    return report_result(
        party_id,
        tournament_id,
        match_id,
        ResultSubmission(
            actor_user_id=initiator.id,
            idempotency_key=walkover.idempotency_key,
            winner_slot=walkover.winner_slot,
            score={'walkover': True},
            ranking={},
            actor_is_admin_or_referee=True,
            admin_comment=comment,
            reason_code='walkover',
            correlation_id=walkover.correlation_id,
        ),
    )
