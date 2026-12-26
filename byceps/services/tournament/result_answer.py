"""
byceps.services.tournament.result_answer
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The opponent answers a reported result that waits for the
confirmation: confirm it, or contest it with a reason, which sends the
match to admin review.

The answer is about the version of the report the opponent has seen.
If the reporter has replaced the report in the meantime, the answer is
refused, so the new version has to be looked at first.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentMatch, DbTournamentMatchResult
from .models import AuditObject, MatchID, MatchResult, MatchState, TournamentID
from .result_reporting_sides import load_match_sides
from .result_service import report_result, ResultSubmission
from .service_helpers import append_audit_log
from .signals import match_disputed
from .tournament_situation import lock_match_of_tournament, TournamentAction


log = structlog.get_logger()


REVIEW_REASON_RESULT_CONTESTED = 'result_contested'


@dataclass(frozen=True, kw_only=True)
class ResultAnswer:
    """The opponent's answer to the version of a report they have seen."""

    actor_user_id: UserID
    lock_version: int


def confirm_reported_result(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    answer: ResultAnswer,
) -> Result[MatchResult, str]:
    """Confirm the result the opponent has reported."""
    waiting_result = _lock_waiting_report(
        party_id, tournament_id, match_id, answer
    )
    if waiting_result.is_err():
        return Err(waiting_result.unwrap_err())
    _, db_result = waiting_result.unwrap()

    return report_result(
        party_id,
        tournament_id,
        match_id,
        ResultSubmission(
            actor_user_id=answer.actor_user_id,
            idempotency_key=f'confirm-{match_id}-v{answer.lock_version}',
            winner_slot=db_result.winner_slot,
            score=dict(db_result.score_json or {}),
            ranking=dict(db_result.ranking_json or {}),
        ),
    )


def contest_reported_result(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    answer: ResultAnswer,
    reason: str,
) -> Result[None, str]:
    """Contest the result the opponent has reported: the tournament
    admins decide the match."""
    reason = reason.strip()
    if not reason:
        return Err(gettext('Please give a reason.'))

    waiting_result = _lock_waiting_report(
        party_id, tournament_id, match_id, answer
    )
    if waiting_result.is_err():
        return Err(waiting_result.unwrap_err())
    db_match, _ = waiting_result.unwrap()

    _send_to_admin_review(db_match, answer.actor_user_id, reason)
    db.session.commit()

    log.info(
        'tournament.result_contested',
        tournament_id=str(tournament_id),
        match_id=str(match_id),
        actor_user_id=str(answer.actor_user_id),
    )
    return Ok(None)


def _lock_waiting_report(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    answer: ResultAnswer,
) -> Result[tuple[DbTournamentMatch, DbTournamentMatchResult], str]:
    """Lock the match, then check that a report of the other side waits
    for this actor, in the version the actor has seen."""
    lock_result = lock_match_of_tournament(
        party_id, tournament_id, match_id, TournamentAction.answer_result
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    _, db_match = lock_result.unwrap()

    db_result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=match_id)
    )
    if (
        db_match.state != MatchState.pending_confirmation.value
        or db_result is None
    ):
        return Err(gettext('No reported result waits for your confirmation.'))

    side_error = _get_side_error(match_id, db_result, answer.actor_user_id)
    if side_error is not None:
        return Err(side_error)

    if db_match.lock_version != answer.lock_version:
        return Err(
            gettext(
                'The report has been changed in the meantime. '
                'Please check it again.'
            )
        )

    return Ok((db_match, db_result))


def _get_side_error(
    match_id: MatchID, db_result: DbTournamentMatchResult, user_id: UserID
) -> str | None:
    sides = load_match_sides(match_id)
    actor_slot_no = sides.slot_no_managed_by(user_id)
    if actor_slot_no is None:
        return gettext('Only participants of this match can answer a report.')

    reporter_id = db_result.submitted_by_user_id
    if reporter_id is not None and (
        sides.slot_no_managed_by(reporter_id) == actor_slot_no
    ):
        return gettext('The other side confirms or contests your report.')

    return None


def _send_to_admin_review(
    db_match: DbTournamentMatch, actor_user_id: UserID, reason: str
) -> None:
    now = datetime.utcnow()
    db_match.state = MatchState.needs_admin_review.value
    db_match.dispute_reason_code = REVIEW_REASON_RESULT_CONTESTED
    db_match.dispute_comment = reason
    db_match.confirmation_deadline_at = None
    db_match.updated_at = now
    db_match.lock_version += 1

    append_audit_log(
        actor_user_id=actor_user_id,
        subject=AuditObject(object_type='match', object_id=db_match.id),
        action='result_contested',
        payload={
            'reason_code': REVIEW_REASON_RESULT_CONTESTED,
            'comment': reason,
        },
        created_at=now,
    )
    match_disputed.send(
        None,
        db_match=db_match,
        actor_user_id=actor_user_id,
        reason_code=REVIEW_REASON_RESULT_CONTESTED,
    )
