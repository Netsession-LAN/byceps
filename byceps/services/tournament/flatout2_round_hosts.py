"""
byceps.services.tournament.flatout2_round_hosts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Setting the host of a FlatOut 2 match by an admin.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentStage,
)
from .gen_flatout2_round_parts import (
    apply_flatout2_match_host,
)
from .models import (
    Match,
    MatchID,
    MatchState,
    ParticipantID,
    StageType,
    TournamentID,
    TournamentStatus,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_match_to_model,
)
from .signals import flatout2_match_host_assigned
from .tournament_situation import (
    lock_match_of_tournament,
    TournamentAction,
)


def set_flatout2_match_host_by_admin(
    party_id: PartyID,
    tournament_id: TournamentID,
    match_id: MatchID,
    host_participant_id: ParticipantID | None,
    initiator: User,
) -> Result[Match, str]:
    lock_result = lock_match_of_tournament(
        party_id, tournament_id, match_id, TournamentAction.set_match_host
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament, db_match = lock_result.unwrap()

    db_stage = _find_flatout2_stage(db_match)
    if db_stage is None:
        return Err(gettext('This match does not belong to a FlatOut 2 stage.'))
    if db_match.state == MatchState.completed.value:
        return Err(
            gettext(
                'The match already has a result. Correct the result to change it.'
            )
        )

    if not _is_allowed_host(match_id, host_participant_id):
        return Err(gettext('The selected host does not play in this match.'))

    previous_host_participant_id = apply_flatout2_match_host(
        db_match, host_participant_id
    )

    _append_host_updated_audit_log(initiator, match_id, host_participant_id)

    if _should_announce_flatout2_host_assignment(
        db_tournament,
        db_match,
        host_participant_id,
        previous_host_participant_id,
    ):
        flatout2_match_host_assigned.send(None, db_match=db_match)

    db.session.commit()
    return Ok(db_match_to_model(db_match))


def _find_flatout2_stage(
    db_match: DbTournamentMatch,
) -> DbTournamentStage | None:
    db_stage = db.session.get(DbTournamentStage, db_match.stage_id)
    if (
        db_stage is None
        or db_stage.type != StageType.ffa_flatout2_single_elimination.value
    ):
        return None
    return db_stage


def _is_allowed_host(
    match_id: MatchID, host_participant_id: ParticipantID | None
) -> bool:
    """Tell whether the participant may host the match, i.e. plays in it
    (or no host is to be set)."""
    return (
        host_participant_id is None
        or host_participant_id in _get_match_slot_participant_ids(match_id)
    )


def _append_host_updated_audit_log(
    initiator: User,
    match_id: MatchID,
    host_participant_id: ParticipantID | None,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='match', object_id=match_id),
        action='flatout2_match_host_updated_by_admin',
        payload={
            'host_participant_id': _format_optional_participant_id(
                host_participant_id
            ),
        },
        created_at=datetime.utcnow(),
    )


def _get_match_slot_participant_ids(match_id: MatchID) -> set[ParticipantID]:
    return {
        slot.participant_id
        for slot in db.session.scalars(
            select(DbTournamentMatchSlot).filter_by(match_id=match_id)
        ).all()
        if slot.participant_id is not None
    }


def _format_optional_participant_id(
    participant_id: ParticipantID | None,
) -> str | None:
    return str(participant_id) if participant_id is not None else None


def _should_announce_flatout2_host_assignment(
    db_tournament,
    db_match: DbTournamentMatch,
    host_participant_id: ParticipantID | None,
    previous_host_participant_id: ParticipantID | None,
) -> bool:
    if host_participant_id is None:
        return False

    return (
        str(host_participant_id) != str(previous_host_participant_id or '')
        and db_tournament.status == TournamentStatus.live.value
        and db_match.state == MatchState.ready.value
    )
