"""
byceps.services.tournament.result_reporting
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The steps of reporting a match result, used by `result_service.report_result`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime, timedelta

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentResultReportReceipt,
)
from .double_grand_final import (
    is_match_marked_as_skipped_double_grand_final,
)
from .match_advancement_byes import is_unresolved_source_slot
from .models import (
    MatchID,
    MatchResult,
    MatchState,
    Stage,
    Tournament,
    TournamentMode,
)
from .report_refusal import get_report_refusal
from .result_reporting_sides import (
    advance_after_completion as advance_after_completion,
    load_match_sides as load_match_sides,
    MatchSides as MatchSides,
)
from .result_reporting_store import (
    ResultReport,
    store_reported_result as store_reported_result,
)
from .models import AuditObject
from .service_helpers import append_audit_log, db_match_result_to_model


# Why a match waits for the admins after a participant's report.
REVIEW_REASON_CONFLICTING_REPORTS = 'conflicting_reports'


def find_result_of_repeated_report(
    match_id: MatchID, idempotency_key: str
) -> Result[MatchResult, str] | None:
    """Return the stored result if this report was already processed."""
    db_receipt = db.session.scalar(
        select(DbTournamentResultReportReceipt).filter_by(
            match_id=match_id,
            idempotency_key=idempotency_key,
        )
    )
    if db_receipt is None:
        return None

    db_existing_result = db.session.get(
        DbTournamentMatchResult, db_receipt.result_id
    )
    if db_existing_result is None:
        return Err('Idempotency receipt references unknown result.')
    return Ok(db_match_result_to_model(db_existing_result))


def validate_report_allowed(
    tournament: Tournament,
    db_match: DbTournamentMatch,
    stage: Stage,
    *,
    actor_is_admin_or_referee: bool,
) -> str | None:
    """Return an error message, or `None` if a result may be reported.

    The tournament's situation has been checked before (see
    `tournament_situation`).
    """
    if not actor_is_admin_or_referee:
        refusal = get_report_refusal(
            tournament, stage, MatchState(db_match.state)
        )
        if refusal is not None:
            return refusal

    if is_match_marked_as_skipped_double_grand_final(stage, db_match.id):
        return gettext(
            'This match is dropped because no second final is needed.'
        )

    return None


def is_conflicting_duel_report(
    tournament: Tournament,
    db_result: DbTournamentMatchResult,
    report: ResultReport,
    reports_agree: bool,
) -> bool:
    if report.by_admin or reports_agree:
        return False

    return tournament.mode == TournamentMode.duel and _was_submitted_by_other(
        db_result, report
    )


def _was_submitted_by_other(
    db_result: DbTournamentMatchResult, report: ResultReport
) -> bool:
    return (
        db_result.submitted_by_user_id is not None
        and db_result.submitted_by_user_id != report.actor_user_id
    )


def apply_match_state(
    db_match: DbTournamentMatch,
    db_result: DbTournamentMatchResult,
    new_state: MatchState,
    report: ResultReport,
    now: datetime,
) -> None:
    db_match.state = new_state.value
    db_match.reported_by_user_id = report.actor_user_id
    db_match.updated_at = now
    db_match.lock_version += 1
    if report.by_admin:
        db_match.confirmed_by_admin_id = report.actor_user_id
        db_result.confirmed_by_admin_id = report.actor_user_id
        db_result.confirmation_comment = report.admin_comment

    if not report.by_admin and new_state == MatchState.pending_confirmation:
        db_match.confirmation_deadline_at = now + timedelta(minutes=15)
    else:
        db_match.confirmation_deadline_at = None

    if not report.by_admin and new_state == MatchState.needs_admin_review:
        db_match.dispute_reason_code = REVIEW_REASON_CONFLICTING_REPORTS
        db_match.dispute_comment = None


def store_receipt_and_audit(
    match_id: MatchID,
    report: ResultReport,
    db_result: DbTournamentMatchResult,
    new_state: MatchState,
    now: datetime,
) -> None:
    """Remember the report (against repeats) and write the audit log."""
    db.session.add(
        DbTournamentResultReportReceipt(
            generate_uuid7(),
            match_id,
            report.idempotency_key,
            db_result.id,
            now,
        )
    )
    append_audit_log(
        actor_user_id=report.actor_user_id,
        subject=AuditObject(object_type='match', object_id=match_id),
        action='result_reported',
        payload={
            'winner_slot': report.winner_slot,
            'score': report.score_data,
            'ranking': report.ranking_data,
            'state': new_state.value,
            'reason_code': report.reason_code,
            'comment': report.admin_comment,
            'correlation_id': report.correlation_id,
        },
        created_at=now,
    )


def get_walkover_error(
    tournament: Tournament, db_match: DbTournamentMatch, report: ResultReport
) -> str | None:
    """A walkover is for a duel without a result; it is checked after
    the match is locked, so a second one at the same time is refused."""
    if report.reason_code != 'walkover':
        return None
    if tournament.mode == TournamentMode.ffa:
        return gettext('Walkovers are not available in free-for-all matches.')
    if db_match.state == MatchState.completed.value:
        return gettext(
            'The match already has a result. Correct the result to change it.'
        )
    return None


def check_duel_slots_occupied(
    tournament: Tournament, sides: MatchSides, report: ResultReport
) -> str | None:
    """A duel result needs both participants; a walkover the winner,
    and an opponent's slot that is either taken or stays empty for
    good (no match that is still open feeds it)."""
    if tournament.mode != TournamentMode.duel:
        return None
    is_walkover = report.reason_code == 'walkover'
    needed = [report.winner_slot] if is_walkover else [1, 2]
    if any(sides.participant_id_in_slot(slot_no) is None for slot_no in needed):
        return gettext(
            'Not all participants of this match have been determined yet.'
        )
    if is_walkover:
        return _get_open_feeder_error(sides)
    return None


def _get_open_feeder_error(sides: MatchSides) -> str | None:
    if any(is_unresolved_source_slot(db_slot) for db_slot in sides.db_slots):
        return gettext(
            'The opponent has not been determined yet: an earlier match '
            'is still open.'
        )
    return None
