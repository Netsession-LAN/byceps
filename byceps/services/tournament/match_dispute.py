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
from sqlalchemy import select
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
from .tournament_queries import (
    find_db_tournament_for_party,
)


log = structlog.get_logger()


DISPUTABLE_MATCH_STATES = frozenset(
    state.value
    for state in (
        MatchState.ready,
        MatchState.in_progress,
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
    db_tournament = find_db_tournament_for_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    dispute = MatchDispute(
        reason_code=dispute.reason_code.strip(),
        comment=dispute.comment.strip(),
        correlation_id=dispute.correlation_id,
    )
    dispute_error = _get_dispute_input_error(dispute)
    if dispute_error is not None:
        return Err(dispute_error)

    match_result = _get_disputable_db_match(tournament_id, match_id)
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


def _get_disputable_db_match(
    tournament_id: TournamentID, match_id: MatchID
) -> Result[DbTournamentMatch, str]:
    db_match = db.session.scalar(
        select(DbTournamentMatch).filter_by(
            id=match_id, tournament_id=tournament_id
        )
    )
    if db_match is None:
        return Err(gettext('Unknown match.'))
    if db_match.state not in DISPUTABLE_MATCH_STATES:
        return Err(
            gettext(
                'A dispute is only possible for open matches. A completed result '
                'can be corrected.'
            )
        )
    return Ok(db_match)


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
