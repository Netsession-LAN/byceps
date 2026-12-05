"""
byceps.services.tournament.confirmation_acceptance
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A report the opponent did not answer in time stands, if the stage says
so (stage setting `accept_report_after_deadline`, off by default):
the timer completes the match as reported instead of handing it to the
admins.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select

from byceps.database import db

from .dbmodels import (
    DbTournament,
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentStage,
)
from .models import AuditObject, MatchState
from .result_reporting import (
    advance_after_completion,
    load_match_sides,
    ResultReport,
)
from .result_service import announce_match_completion
from .service_helpers import append_audit_log, db_stage_to_model


ACCEPT_REPORT_AFTER_DEADLINE_SETTING_KEY = 'accept_report_after_deadline'

REASON_ACCEPTED_AFTER_DEADLINE = 'accepted_after_deadline'


def accepts_report_after_deadline(
    stage_settings: dict[str, Any] | None,
) -> bool:
    """Tell whether an unanswered report stands after the deadline."""
    return bool(
        (stage_settings or {}).get(ACCEPT_REPORT_AFTER_DEADLINE_SETTING_KEY)
    )


def find_accepting_stage(
    db_match: DbTournamentMatch,
) -> DbTournamentStage | None:
    """Return the stage of the match if it accepts unanswered reports."""
    db_stage = db.session.get(DbTournamentStage, db_match.stage_id)
    if db_stage is None or not accepts_report_after_deadline(
        db_stage.settings_json
    ):
        return None
    return db_stage


def accept_report(
    db_tournament: DbTournament,
    db_match: DbTournamentMatch,
    db_stage: DbTournamentStage,
    now: datetime,
) -> None:
    """Complete the match (locked by the caller) as it was reported."""
    db_result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=db_match.id)
    )
    if db_result is None:
        return

    db_match.state = MatchState.completed.value
    db_match.confirmation_deadline_at = None
    db_match.updated_at = now
    db_match.lock_version += 1
    append_audit_log(
        actor_user_id=None,
        subject=AuditObject(object_type='match', object_id=db_match.id),
        action='result_accepted_after_deadline',
        payload={'reason_code': REASON_ACCEPTED_AFTER_DEADLINE},
        created_at=now,
    )

    stage = db_stage_to_model(db_stage)
    sides = load_match_sides(db_match.id)
    advance_after_completion(
        db_tournament.id, stage, db_match.id, sides, db_result.winner_slot
    )
    announce_match_completion(
        db_tournament, db_match, stage, sides, _to_report(db_match, db_result)
    )


def _to_report(
    db_match: DbTournamentMatch, db_result: DbTournamentMatchResult
) -> ResultReport:
    return ResultReport(
        actor_user_id=db_result.submitted_by_user_id,
        idempotency_key=f'deadline-{db_match.id}-v{db_match.lock_version}',
        winner_slot=db_result.winner_slot,
        score_data=dict(db_result.score_json or {}),
        ranking_data=dict(db_result.ranking_json or {}),
        by_admin=False,
        admin_comment=None,
        reason_code=REASON_ACCEPTED_AFTER_DEADLINE,
        correlation_id=None,
    )
