"""
byceps.services.tournament.tournament_lifecycle_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Lifecycle of a tournament: publish, back to draft, close, cancel, delete.

Each step locks the tournament first and checks afterwards, so two
steps at the same time (or a step and a change of the structure or
the field) run one after the other.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import delete, select, update

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import domain_service
from .coin_cancel_refunds import refund_all_coins_of_canceled_tournament
from .dbmodels import (
    DbTournamentAdmin,
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentParticipant,
    DbTournamentPrize,
    DbTournamentRegistration,
    DbTournamentStage,
    DbTournamentTeamMember,
)
from .match_ready import announce_match_ready
from .not_ready_withdrawal import withdraw_not_ready_participants
from .models import (
    StageStatus,
    Tournament,
    TournamentID,
    TournamentStatus,
)
from .registration_validation import (
    validate_bracket_ready_team_sizes,
)
from .models import AuditObject
from .service_helpers import (
    append_audit_log,
    db_tournament_to_model,
)
from .signals import (
    tournament_canceled,
    tournament_closed,
    tournament_deleting,
    tournament_published,
    tournament_published_committed,
)
from .stage_activation import (
    activate_prepared_matches_for_live_tournament,
    activate_prepared_stages_for_live_tournament,
    delete_stage_matches,
    demote_prepared_matches_for_draft_tournament,
)
from .tournament_closing import validate_can_close
from .tournament_queries import (
    get_participants_for_tournament,
    get_stages_for_tournament,
)
from .tournament_situation import lock_tournament_of_party


def publish_tournament(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Tournament, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(_unknown_tournament_message())

    tournament = db_tournament_to_model(db_tournament)
    stages = get_stages_for_tournament(party_id, tournament_id)
    participants = get_participants_for_tournament(party_id, tournament_id)
    team_size_validation_result = validate_bracket_ready_team_sizes(
        tournament, participants
    )
    if team_size_validation_result.is_err():
        return Err(team_size_validation_result.unwrap_err())

    validation_result = domain_service.validate_publishable(
        tournament, stages, participants
    )
    if validation_result.is_err():
        return Err(validation_result.unwrap_err())

    # Teams not ready leave before the start, like a deregistration.
    withdraw_not_ready_participants(tournament, initiator.id, datetime.utcnow())

    db_tournament.status = TournamentStatus.live.value
    db_tournament.updated_at = datetime.utcnow()

    activate_prepared_stages_for_live_tournament(tournament_id, stages)
    db_ready_matches = activate_prepared_matches_for_live_tournament(
        tournament_id
    )

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_published',
        payload={},
        created_at=datetime.utcnow(),
    )
    tournament_published.send(
        None, db_tournament=db_tournament, initiator_id=initiator.id
    )
    for db_match in db_ready_matches:
        announce_match_ready(db_match)

    db.session.commit()

    tournament_published_committed.send(None, db_tournament=db_tournament)

    return Ok(db_tournament_to_model(db_tournament))


def close_tournament(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Tournament, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(_unknown_tournament_message())

    if (close_check := validate_can_close(db_tournament)).is_err():
        return close_check

    db_tournament.status = TournamentStatus.closed.value
    db_tournament.registration_open = False
    db_tournament.updated_at = datetime.utcnow()
    db.session.execute(
        update(DbTournamentStage)
        .where(DbTournamentStage.tournament_id == tournament_id)
        .values(status=StageStatus.closed.value)
    )

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_closed',
        payload={},
        created_at=datetime.utcnow(),
    )
    tournament_closed.send(
        None, db_tournament=db_tournament, initiator_id=initiator.id
    )
    db.session.commit()
    return Ok(db_tournament_to_model(db_tournament))


def cancel_tournament(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Tournament, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(_unknown_tournament_message())

    if db_tournament.status == TournamentStatus.closed.value:
        return Err(gettext('Completed tournaments cannot be canceled.'))

    if db_tournament.status == TournamentStatus.canceled.value:
        return Err(gettext('The tournament has already been canceled.'))

    db_tournament.status = TournamentStatus.canceled.value
    db_tournament.registration_open = False
    db_tournament.updated_at = datetime.utcnow()
    refund_all_coins_of_canceled_tournament(
        party_id, db_tournament_to_model(db_tournament), initiator.id
    )

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_canceled',
        payload={},
        created_at=datetime.utcnow(),
    )
    tournament_canceled.send(
        None, db_tournament=db_tournament, initiator_id=initiator.id
    )
    db.session.commit()

    return Ok(db_tournament_to_model(db_tournament))


def unpublish_tournament(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[Tournament, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(_unknown_tournament_message())

    if db_tournament.status != TournamentStatus.live.value:
        return Err(
            gettext('Only the start of a running tournament can be undone.')
        )

    if _has_reported_results(tournament_id):
        return Err(
            gettext(
                'Once results have been reported, the start can no longer be '
                'undone.'
            )
        )

    db_tournament.status = TournamentStatus.draft.value
    db_tournament.updated_at = datetime.utcnow()

    db_live_stages = db.session.scalars(
        select(DbTournamentStage)
        .filter_by(tournament_id=tournament_id)
        .filter(DbTournamentStage.status == StageStatus.live.value)
    ).all()
    for db_stage in db_live_stages:
        db_stage.status = StageStatus.draft.value

    demote_prepared_matches_for_draft_tournament(tournament_id)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_unpublished',
        payload={'live_stage_count': len(db_live_stages)},
        created_at=datetime.utcnow(),
    )
    db.session.commit()

    return Ok(db_tournament_to_model(db_tournament))


def _has_reported_results(tournament_id: TournamentID) -> bool:
    return (
        db.session.scalar(
            select(
                select(DbTournamentMatchResult.id)
                .join(
                    DbTournamentMatch,
                    DbTournamentMatchResult.match_id == DbTournamentMatch.id,
                )
                .filter(DbTournamentMatch.tournament_id == tournament_id)
                .filter(
                    DbTournamentMatchResult.submitted_by_user_id.is_not(None)
                )
                .exists()
            )
        )
        or False
    )


def delete_tournament(
    party_id: PartyID, tournament_id: TournamentID, initiator: User
) -> Result[None, str]:
    db_tournament = lock_tournament_of_party(party_id, tournament_id)
    if db_tournament is None:
        return Err(_unknown_tournament_message())

    if db_tournament.status not in {
        TournamentStatus.draft.value,
        TournamentStatus.canceled.value,
    }:
        return Err(
            gettext(
                'Only drafts and canceled tournaments can be deleted. Cancel the '
                'tournament first.'
            )
        )

    # Order matters because of foreign keys.
    _delete_stages_with_matches(tournament_id)
    _delete_participants_and_registrations(tournament_id)
    # Let optional parts (e.g. notifications) delete their rows that
    # reference the tournament.
    tournament_deleting.send(None, tournament_id=tournament_id)
    _delete_admins_and_prizes(tournament_id)

    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_deleted',
        payload={'slug': db_tournament.slug, 'title': db_tournament.title},
        created_at=datetime.utcnow(),
    )

    db.session.delete(db_tournament)
    db.session.commit()

    return Ok(None)


def _delete_stages_with_matches(tournament_id: TournamentID) -> None:
    stage_ids = db.session.scalars(
        select(DbTournamentStage.id).filter_by(tournament_id=tournament_id)
    ).all()
    for stage_id in stage_ids:
        delete_stage_matches(stage_id)

    db.session.execute(
        delete(DbTournamentStage).filter_by(tournament_id=tournament_id)
    )


def _delete_participants_and_registrations(tournament_id: TournamentID) -> None:
    participant_ids = db.session.scalars(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament_id
        )
    ).all()
    if participant_ids:
        db.session.execute(
            delete(DbTournamentTeamMember).filter(
                DbTournamentTeamMember.participant_id.in_(participant_ids)
            )
        )

    db.session.execute(
        delete(DbTournamentParticipant).filter_by(tournament_id=tournament_id)
    )
    db.session.execute(
        delete(DbTournamentRegistration).filter_by(tournament_id=tournament_id)
    )


def _delete_admins_and_prizes(tournament_id: TournamentID) -> None:
    db.session.execute(
        delete(DbTournamentAdmin).filter_by(tournament_id=tournament_id)
    )
    db.session.execute(
        delete(DbTournamentPrize).filter_by(tournament_id=tournament_id)
    )


def _unknown_tournament_message() -> str:
    return gettext('Unknown tournament.')
