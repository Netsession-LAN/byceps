"""
byceps.services.tournament.stage_structure_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The structure of a tournament as a whole: create it from a stage
template, remove it again (before anything has been drawn), and change
how many advance from one stage to the next.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result

from . import stage_service
from .dbmodels import DbTournament, DbTournamentStage
from .models import (
    Stage,
    StageID,
    Tournament,
    TournamentID,
    TournamentStatus,
)
from .service_helpers import db_tournament_to_model
from .signals import tournament_updated_committed
from .stage_drawn import has_drawn_entrants
from .stage_deletion import delete_locked_stage
from .stage_service import StageDetails
from .stage_template_models import StageTemplate, StageTemplateRequest
from .tournament_queries import get_stages_for_tournament
from .tournament_situation import (
    lock_tournament_for,
    lock_tournament_of_party,
    TournamentAction,
)
from .tournament_update import update_locked_tournament
from .tourney_tournament_fields import field_values_from_tournament


MAX_QUALIFIER_COUNT = 128


def create_structure(
    tournament: Tournament,
    template: StageTemplate,
    values: Mapping[str, Any],
    initiator: User,
) -> Result[list[Stage], str]:
    """Create the stages of a tournament without stages from the
    template; the tournament takes the template's mode.

    All of it happens under the lock of the tournament and in one
    transaction: the checks see what other actions committed, and a
    refused template leaves the mode as it was.
    """
    lock_result = lock_tournament_for(
        tournament.party_id, tournament.id, TournamentAction.build_stages
    )
    if lock_result.is_err():
        return Err(lock_result.unwrap_err())
    db_tournament = lock_result.unwrap()

    if get_stages_for_tournament(tournament.party_id, tournament.id):
        db.session.rollback()
        return Err(gettext('The tournament already has stages.'))

    mode_result = _adopt_mode(db_tournament, template, initiator)
    if mode_result.is_err():
        db.session.rollback()
        return Err(mode_result.unwrap_err())

    result = template.apply(
        StageTemplateRequest(
            party_id=tournament.party_id,
            tournament_id=tournament.id,
            participant_limit=db_tournament.participant_limit,
            values=values,
            initiator=initiator,
        )
    )
    if result.is_err():
        db.session.rollback()
    elif mode_result.unwrap():
        tournament_updated_committed.send(None, db_tournament=db_tournament)
    return result


def _adopt_mode(
    db_tournament: DbTournament, template: StageTemplate, initiator: User
) -> Result[bool, str]:
    """Give the locked tournament the template's mode (not committed);
    return whether it changed."""
    if db_tournament.mode == template.mode.value:
        return Ok(False)

    tournament = db_tournament_to_model(db_tournament)
    values = replace(
        field_values_from_tournament(tournament), mode=template.mode
    )
    return update_locked_tournament(db_tournament, initiator, values).map(
        lambda _: True
    )


def get_structure_removal_refusal(
    tournament: Tournament, stages: list[Stage]
) -> str | None:
    """Return why the structure must not be removed now, or `None`."""
    if tournament.status != TournamentStatus.draft:
        return gettext('The structure can only be replaced in draft.')

    if any(
        has_drawn_entrants(stage.id, stage.settings or {}) for stage in stages
    ):
        return gettext(
            'Participants have already been drawn. Reset the stages to '
            'replace the structure.'
        )

    return None


def remove_structure(
    tournament: Tournament, initiator: User
) -> Result[None, str]:
    """Delete all stages of the tournament, if nothing has been drawn –
    in one transaction, under the lock of the tournament."""
    db_tournament = lock_tournament_of_party(tournament.party_id, tournament.id)
    if db_tournament is None:
        return Err(gettext('Unknown tournament.'))

    stages = get_stages_for_tournament(tournament.party_id, tournament.id)
    refusal = get_structure_removal_refusal(
        db_tournament_to_model(db_tournament), stages
    )
    if refusal is not None:
        db.session.rollback()
        return Err(refusal)

    # Deleting a preliminary round of the stage builder deletes its
    # group or round stages, too; so look again after each deletion.
    while remaining := _get_db_stages(tournament.id):
        delete_locked_stage(tournament.id, remaining[0], initiator)

    db.session.commit()
    return Ok(None)


def _get_db_stages(tournament_id: TournamentID) -> list[DbTournamentStage]:
    return list(
        db.session.scalars(
            select(DbTournamentStage)
            .filter_by(tournament_id=tournament_id)
            .order_by(DbTournamentStage.order_no.asc())
        )
    )


def set_qualifier_count(
    party_id: PartyID,
    target: Stage,
    count: int,
    initiator: User,
) -> Result[Stage, str]:
    """Set how many of each source stage (or group) advance into the
    target stage; an explicit count replaces the automatic one of the
    stage builder."""
    settings = dict(target.settings or {})
    if settings.get('participant_source_mode') != 'stage_qualifiers':
        return Err(gettext('This stage does not take the best of others.'))

    if not 1 <= count <= MAX_QUALIFIER_COUNT:
        return Err(
            gettext(
                'The top count for qualification must be between 1 and 128.'
            )
        )

    settings['qualifier_top_n'] = count
    settings['builder_auto_qualifier_count'] = False
    return stage_service.update_stage(
        party_id,
        target.tournament_id,
        StageID(target.id),
        StageDetails(
            type=target.type,
            name=target.name,
            settings=settings,
            participant_source_only=True,
        ),
        initiator,
    )
