"""
byceps.services.tournament.result_contest
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A participant contests a completed result, if the stage allows it
(stage setting `completed_result_contestable`, off by default): the
match is disputed, and the tournament admins decide.

Only the side that did not report the result contests it, so a result
both sides have agreed on is not contested, nor one the admins have
entered, nor one whose following match (in a Swiss stage: a later
round) already has a result. Each side contests a result once.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import UserID
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentAuditLog,
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentStage,
)
from .models import AuditObject, MatchID, MatchState, StageType, TournamentID
from .result_deletion_blockers import find_match_result_delete_blocker
from .result_reporting_sides import load_match_sides, MatchSides
from .service_helpers import append_audit_log
from .signals import match_disputed
from .tournament_situation import lock_match_of_tournament, TournamentAction


COMPLETED_RESULT_CONTESTABLE_SETTING_KEY = 'completed_result_contestable'

REVIEW_REASON_COMPLETED_RESULT_CONTESTED = 'completed_result_contested'


def is_completed_result_contestable(
    stage_settings: dict[str, Any] | None,
) -> bool:
    """Tell whether participants may contest completed results."""
    return bool(
        (stage_settings or {}).get(COMPLETED_RESULT_CONTESTABLE_SETTING_KEY)
    )


def contest_completed_result(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    actor_user_id: UserID,
    reason: str,
) -> Result[None, str]:
    """Contest the completed result of the match."""
    reason = reason.strip()
    if not reason:
        return Err(gettext('Please give a reason.'))

    lock_result = lock_match_of_tournament(
        party_id, tournament_id, match_id, TournamentAction.answer_result
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    _, db_match = lock_result.unwrap()

    slot_result = _get_contesting_slot(db_match, actor_user_id)
    if slot_result.is_err():
        return Err(slot_result.unwrap_err())

    _dispute(db_match, actor_user_id, slot_result.unwrap(), reason)
    db.session.commit()
    return Ok(None)


def can_contest_completed_result(
    match_id: MatchID, actor_user_id: UserID
) -> bool:
    """Tell whether the actor can contest the match's result now."""
    db_match = db.session.get(DbTournamentMatch, match_id)
    if db_match is None:
        return False
    return _get_contesting_slot(db_match, actor_user_id).is_ok()


def _get_contesting_slot(
    db_match: DbTournamentMatch, actor_user_id: UserID
) -> Result[int, str]:
    match_error = _get_match_error(db_match)
    if match_error is not None:
        return Err(match_error)

    sides = load_match_sides(db_match.id)
    slot_no = sides.slot_no_managed_by(actor_user_id)
    if slot_no is None:
        return Err(
            gettext('Only participants of this match can contest its result.')
        )
    if slot_no in _get_agreeing_slots(db_match, sides):
        return Err(gettext('Your side has reported or confirmed this result.'))
    if _has_side_contested(db_match.id, slot_no):
        return Err(gettext('Your side has already contested this result.'))

    return Ok(slot_no)


def _get_match_error(db_match: DbTournamentMatch) -> str | None:
    if db_match.state != MatchState.completed.value:
        return gettext('Only a completed result can be contested.')

    db_stage = db.session.get(DbTournamentStage, db_match.stage_id)
    if db_stage is None or not is_completed_result_contestable(
        db_stage.settings_json
    ):
        return gettext('Results of this stage cannot be contested.')

    return _get_result_error(db_match, db_stage)


def _get_result_error(
    db_match: DbTournamentMatch, db_stage: DbTournamentStage
) -> str | None:
    """A later result fixes this one; the admins' own is not contested."""
    if find_match_result_delete_blocker(db_match.id) is not None:
        return gettext('A following match already has a result.')

    if _is_later_swiss_round_played(db_match, db_stage):
        return gettext('A later round already has a result.')

    db_result = _get_db_result(db_match.id)
    if db_result is None or not _was_reported_by_participants(db_result):
        return gettext('The tournament admins have decided this result.')

    return None


def _get_db_result(match_id: MatchID) -> DbTournamentMatchResult | None:
    return db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=match_id)
    )


def _is_later_swiss_round_played(
    db_match: DbTournamentMatch, db_stage: DbTournamentStage
) -> bool:
    """A Swiss round pairs by the records of the rounds before it."""
    if db_stage.type != StageType.swiss.value:
        return False

    return (
        db.session.scalar(
            select(DbTournamentMatchResult.id)
            .join(
                DbTournamentMatch,
                DbTournamentMatch.id == DbTournamentMatchResult.match_id,
            )
            .filter(DbTournamentMatch.stage_id == db_match.stage_id)
            .filter(DbTournamentMatch.round_no > db_match.round_no)
            .limit(1)
        )
        is not None
    )


def _get_agreeing_slots(
    db_match: DbTournamentMatch, sides: MatchSides
) -> set[int]:
    """The sides that reported or confirmed the result."""
    db_result = _get_db_result(db_match.id)
    if db_result is None:
        return set()

    user_ids = {db_result.submitted_by_user_id, db_result.confirmed_by_user_id}
    return {
        slot_no
        for user_id in user_ids - {None}
        if (slot_no := sides.slot_no_managed_by(user_id)) is not None
    }


def _was_reported_by_participants(db_result: DbTournamentMatchResult) -> bool:
    """A result the admins entered, and one that followed automatically
    (a bye), was not reported by participants."""
    return (
        db_result.confirmed_by_admin_id is None
        and db_result.submitted_by_user_id is not None
    )


def _has_side_contested(match_id: MatchID, slot_no: int) -> bool:
    payloads = db.session.scalars(
        select(DbTournamentAuditLog.payload_json).filter_by(
            object_type='match',
            object_id=match_id,
            action='completed_result_contested',
        )
    ).all()
    return any(payload.get('slot_no') == slot_no for payload in payloads)


def _dispute(
    db_match: DbTournamentMatch,
    actor_user_id: UserID,
    slot_no: int,
    reason: str,
) -> None:
    now = datetime.utcnow()
    db_match.state = MatchState.disputed.value
    db_match.dispute_reason_code = REVIEW_REASON_COMPLETED_RESULT_CONTESTED
    db_match.dispute_comment = reason
    db_match.updated_at = now
    db_match.lock_version += 1

    append_audit_log(
        actor_user_id=actor_user_id,
        subject=AuditObject(object_type='match', object_id=db_match.id),
        action='completed_result_contested',
        payload={
            'reason_code': REVIEW_REASON_COMPLETED_RESULT_CONTESTED,
            'comment': reason,
            'slot_no': slot_no,
        },
        created_at=now,
    )
    match_disputed.send(
        None,
        db_match=db_match,
        actor_user_id=actor_user_id,
        reason_code=REVIEW_REASON_COMPLETED_RESULT_CONTESTED,
    )
