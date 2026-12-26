"""
byceps.services.tournament.match_dispute
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Disputes put open matches on hold for admin review.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from flask_babel import gettext
import structlog

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentMatch
from .models import (
    Match,
    MatchID,
    MatchState,
    TournamentID,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_match_to_model,
)
from .signals import match_disputed
from .tournament_situation import (
    lock_match_of_tournament,
    TournamentAction,
)


log = structlog.get_logger()


DISPUTABLE_MATCH_STATES = frozenset(
    state.value
    for state in (
        MatchState.ready,
        MatchState.pending_confirmation,
        MatchState.needs_admin_review,
    )
)


@dataclass(frozen=True, kw_only=True)
class MatchDispute:
    """Why an admin puts an open match on hold for review."""

    reason_code: str
    comment: str
    correlation_id: str | None = None


def open_match_dispute(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    initiator: User,
    dispute: MatchDispute,
) -> Result[Match, str]:
    dispute = MatchDispute(
        reason_code=dispute.reason_code.strip(),
        comment=dispute.comment.strip(),
        correlation_id=dispute.correlation_id,
    )
    dispute_error = _get_dispute_input_error(dispute)
    if dispute_error is not None:
        return Err(dispute_error)

    match_result = _lock_disputable_db_match(party_id, tournament_id, match_id)
    if match_result.is_err():
        return Err(match_result.unwrap_err())
    db_match = match_result.unwrap()

    _mark_match_disputed(db_match, initiator, dispute)

    db.session.commit()

    log.info(
        'tournament.match_disputed',
        tournament_id=str(tournament_id),
        match_id=str(match_id),
        actor_user_id=str(initiator.id),
        reason_code=dispute.reason_code,
        correlation_id=dispute.correlation_id,
    )

    return Ok(db_match_to_model(db_match))


def _get_dispute_input_error(dispute: MatchDispute) -> str | None:
    if not dispute.reason_code:
        return gettext('Please specify a reason.')
    if not dispute.comment:
        return gettext('Please enter a comment.')
    return None


def _lock_disputable_db_match(
    party_id: PartyID, tournament_id: TournamentID, match_id: MatchID
) -> Result[DbTournamentMatch, str]:
    """Lock the match, then check that it can be disputed: a second
    dispute or a result at the same time waits and is then checked
    against what it has written."""
    lock_result = lock_match_of_tournament(
        party_id, tournament_id, match_id, TournamentAction.dispute_match
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    _, db_match = lock_result.unwrap()

    refusal = _get_state_refusal(db_match.state)
    if refusal is not None:
        return Err(refusal)
    return Ok(db_match)


def _get_state_refusal(state: str) -> str | None:
    if state in DISPUTABLE_MATCH_STATES:
        return None
    if state == MatchState.disputed.value:
        return gettext('The match is already disputed.')
    if state == MatchState.pending.value:
        return gettext(
            'Not all participants of this match have been determined yet.'
        )
    return gettext(
        'A dispute is only possible for open matches. A completed result '
        'can be corrected.'
    )


def _mark_match_disputed(
    db_match: DbTournamentMatch, initiator: User, dispute: MatchDispute
) -> None:
    db_match.state = MatchState.disputed.value
    db_match.dispute_reason_code = dispute.reason_code
    db_match.dispute_comment = dispute.comment
    db_match.updated_at = datetime.utcnow()

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='match', object_id=db_match.id),
        action='match_disputed',
        payload={
            'reason_code': dispute.reason_code,
            'comment': dispute.comment,
            'correlation_id': dispute.correlation_id,
        },
        created_at=datetime.utcnow(),
    )

    match_disputed.send(
        None,
        db_match=db_match,
        actor_user_id=initiator.id,
        reason_code=dispute.reason_code,
    )
