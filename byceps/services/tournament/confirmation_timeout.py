"""
byceps.services.tournament.confirmation_timeout
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Results the opponent did not confirm in time go to admin review, or
stand if the stage says so (see `confirmation_acceptance`).

Run by the timer. It waits for a change of the structure or the field
of a tournament (the change comes first), but not for an action on a
match (a confirmation, an admin decision): such a match is left for the
next run, and a second timer takes the other matches. The action on the
match comes first; the timer checks the match again after it has
locked it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select

from byceps.database import db

from .confirmation_acceptance import accept_report, find_accepting_stage
from .dbmodels import DbTournament, DbTournamentMatch
from .models import AuditObject, MatchState, TournamentID, TournamentStatus
from .service_helpers import append_audit_log
from .stage_completion import announce_committed_stage_completions


REVIEW_REASON_CONFIRMATION_TIMEOUT = 'confirmation_timeout'


def resolve_pending_confirmations() -> int:
    """Send results the opponent did not confirm in time to admin
    review; return the number of matches."""
    now = datetime.utcnow()
    count = 0
    for tournament_id in _find_tournament_ids_with_overdue_matches(now):
        count += _resolve_in_tournament(tournament_id, now)
        db.session.commit()
        announce_committed_stage_completions()
    return count


def _find_tournament_ids_with_overdue_matches(
    now: datetime,
) -> list[TournamentID]:
    return list(
        db.session.scalars(
            _select_overdue_matches(now)
            .with_only_columns(DbTournamentMatch.tournament_id)
            .distinct()
        ).all()
    )


def _resolve_in_tournament(tournament_id: TournamentID, now: datetime) -> int:
    db_tournament = db.session.scalar(
        select(DbTournament)
        .filter_by(id=tournament_id)
        .with_for_update(read=True)
        .execution_options(populate_existing=True)
    )
    if db_tournament is None:
        return 0
    if db_tournament.status != TournamentStatus.live.value:
        # A canceled tournament keeps its matches as they are.
        return 0

    db_matches = db.session.scalars(
        _select_overdue_matches(now)
        .filter_by(tournament_id=tournament_id)
        .with_for_update(skip_locked=True)
        .execution_options(populate_existing=True)
    ).all()
    for db_match in db_matches:
        db_stage = find_accepting_stage(db_match)
        if db_stage is not None:
            accept_report(db_tournament, db_match, db_stage, now)
        else:
            _send_to_admin_review(db_match, now)
    return len(db_matches)


def _select_overdue_matches(now: datetime):
    return (
        select(DbTournamentMatch)
        .filter(
            DbTournamentMatch.state == MatchState.pending_confirmation.value
        )
        .filter(DbTournamentMatch.confirmation_deadline_at < now)
    )


def _send_to_admin_review(db_match: DbTournamentMatch, now: datetime) -> None:
    db_match.state = MatchState.needs_admin_review.value
    db_match.dispute_reason_code = REVIEW_REASON_CONFIRMATION_TIMEOUT
    db_match.dispute_comment = None
    db_match.updated_at = now
    db_match.confirmation_deadline_at = None
    append_audit_log(
        actor_user_id=None,
        subject=AuditObject(object_type='match', object_id=db_match.id),
        action='result_confirmation_timed_out',
        payload={'reason_code': REVIEW_REASON_CONFIRMATION_TIMEOUT},
        created_at=now,
    )
