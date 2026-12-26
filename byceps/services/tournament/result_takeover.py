"""
byceps.services.tournament.result_takeover
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The participants' reports of a match that waits for a decision, and an
admin who takes one of them over with a single click.

The match stores one result; a contradicting second report replaces
it. Both reports are kept in the audit log, so they are read from
there: every report since the match was last decided or its result
deleted, the latest one per participant.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User, UserID
from byceps.util.result import Err, Result

from .dbmodels import DbTournamentAuditLog, DbTournamentMatch
from .models import MatchID, MatchResult, MatchState, TournamentID
from .result_reporting_store import REASON_REPORT_ACCEPTED
from .result_service import report_result, ResultSubmission
from .tournament_situation import lock_match_of_tournament, TournamentAction


_DECIDED_MARKERS = frozenset({'result_deleted'})
_WAITING_STATES = frozenset(
    {MatchState.pending_confirmation.value, MatchState.needs_admin_review.value}
)


@dataclass(frozen=True, kw_only=True)
class ReportedVersion:
    """A participant's report of a match, as the audit log keeps it."""

    id: UUID
    actor_user_id: UserID
    winner_slot: int | None
    score: dict[str, Any]
    ranking: dict[str, Any]
    created_at: datetime


def get_open_reports(match_id: MatchID) -> list[ReportedVersion]:
    """Return the participants' reports since the match was last decided,
    the latest one per participant, oldest first."""
    latest_by_actor: dict[UserID, ReportedVersion] = {}
    for db_entry in _get_result_entries(match_id):
        if _ends_open_reports(db_entry):
            latest_by_actor.clear()
        elif db_entry.actor_user_id is not None:
            latest_by_actor[db_entry.actor_user_id] = _to_version(db_entry)
    return sorted(latest_by_actor.values(), key=lambda v: v.created_at)


def _get_result_entries(match_id: MatchID) -> list[DbTournamentAuditLog]:
    return list(
        db.session.scalars(
            select(DbTournamentAuditLog)
            .filter_by(object_type='match', object_id=match_id)
            .filter(
                DbTournamentAuditLog.action.in_(
                    {'result_reported', *_DECIDED_MARKERS}
                )
            )
            .order_by(DbTournamentAuditLog.created_at.asc())
        ).all()
    )


def _ends_open_reports(db_entry: DbTournamentAuditLog) -> bool:
    if db_entry.action in _DECIDED_MARKERS:
        return True
    return (db_entry.payload_json or {}).get('state') not in _WAITING_STATES


def _to_version(db_entry: DbTournamentAuditLog) -> ReportedVersion:
    payload = db_entry.payload_json or {}
    return ReportedVersion(
        id=db_entry.id,
        actor_user_id=db_entry.actor_user_id,
        winner_slot=payload.get('winner_slot'),
        score=dict(payload.get('score') or {}),
        ranking=dict(payload.get('ranking') or {}),
        created_at=db_entry.created_at,
    )


def accept_reported_result(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    admin: User,
    report_id: UUID,
) -> Result[MatchResult, str]:
    """Decide the match as one participant has reported it; no comment
    is needed."""
    lock_result = lock_match_of_tournament(
        party_id, tournament_id, match_id, TournamentAction.enter_result
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    _, db_match = lock_result.unwrap()

    version = _find_open_report(db_match, report_id)
    if version is None:
        return Err(gettext('This report no longer waits for a decision.'))

    return report_result(
        party_id,
        tournament_id,
        match_id,
        ResultSubmission(
            actor_user_id=admin.id,
            idempotency_key=f'accept-{report_id}',
            winner_slot=version.winner_slot,
            score=version.score,
            ranking=version.ranking,
            actor_is_admin_or_referee=True,
            reason_code=REASON_REPORT_ACCEPTED,
        ),
    )


def _find_open_report(
    db_match: DbTournamentMatch, report_id: UUID
) -> ReportedVersion | None:
    if db_match.state not in _WAITING_STATES:
        return None
    return next(
        (
            version
            for version in get_open_reports(db_match.id)
            if version.id == report_id
        ),
        None,
    )
