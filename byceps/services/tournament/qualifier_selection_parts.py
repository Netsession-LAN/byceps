"""
byceps.services.tournament.qualifier_selection_parts
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Source stages and per-match selection used by the qualifier selection.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext, lazy_gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result

from .dbmodels import DbTournamentStage
from .models import Participant, ParticipantID, Stage, TournamentID
from .participant_admin_service import get_participants_by_ids
from .qualifier_ranking import (
    get_ranked_participant_ids_by_match_for_stage,
)
from .stage_service import parse_source_stage_ids


TOO_FEW_QUALIFIED = lazy_gettext(
    'Too few qualified participants for this stage. Adjust the source '
    'stages or the top count.'
)


def _get_qualifier_top_n_per_match(stage: Stage) -> Result[int, str]:
    try:
        top_n_per_match = int(
            (stage.settings or {}).get('qualifier_top_n_per_match') or 0
        )
    except TypeError, ValueError:
        top_n_per_match = 0
    if top_n_per_match < 1 or top_n_per_match > 16:
        return Err(gettext('Invalid top count per match for qualification.'))
    return Ok(top_n_per_match)


def _select_top_per_match_of_stages(
    db_source_stages: list[DbTournamentStage],
    tournament_id: TournamentID,
    top_n_per_match: int,
) -> Result[list[ParticipantID], str]:
    selected_participant_ids: list[ParticipantID] = []
    for db_source_stage in db_source_stages:
        ranked_result = get_ranked_participant_ids_by_match_for_stage(
            db_source_stage.id, tournament_id, top_n_per_match=top_n_per_match
        )
        if ranked_result.is_err():
            return _source_stage_error(
                db_source_stage, ranked_result.unwrap_err()
            )
        selected_participant_ids.extend(ranked_result.unwrap())
    return Ok(selected_participant_ids)


def _require_enough_qualified(
    participants: list[Participant],
) -> Result[list[Participant], str]:
    if len(participants) < 2:
        return Err(str(TOO_FEW_QUALIFIED))

    return Ok(participants)


def _refuse_qualified_twice(
    party_id: PartyID, participant_ids: list[ParticipantID]
) -> Result[list[ParticipantID], str]:
    """Refuse when a participant qualified more than once (from two
    source stages, or from two matches), instead of merging them and
    leaving the stage short."""
    seen: set[ParticipantID] = set()
    twice: list[ParticipantID] = []
    for participant_id in participant_ids:
        if participant_id in seen and participant_id not in twice:
            twice.append(participant_id)
        seen.add(participant_id)
    if not twice:
        return Ok(participant_ids)

    names = ', '.join(
        participant.name
        for participant in _participants_in_order(party_id, twice)
    )
    return Err(
        gettext(
            'These participants qualified more than once: %(names)s. '
            'Change the source stages so that everyone qualifies only once.',
            names=names,
        )
    )


def _get_source_stage_ids(stage: Stage) -> Result[list, str]:
    source_stage_ids = parse_source_stage_ids(
        (stage.settings or {}).get('qualifier_source_stage_ids', [])
    )
    if not source_stage_ids:
        return Err(
            gettext(
                'No source stages configured. Please define the source stages for '
                'the qualification first.'
            )
        )
    if stage.id in source_stage_ids:
        return Err(gettext('A stage cannot be its own source of qualifiers.'))
    return Ok(source_stage_ids)


def _load_source_stages(
    tournament_id: TournamentID, source_stage_ids: list
) -> Result[list[DbTournamentStage], str]:
    unique_source_stage_ids = list(dict.fromkeys(source_stage_ids))
    db_source_stages = db.session.scalars(
        select(DbTournamentStage)
        .filter_by(tournament_id=tournament_id)
        .filter(DbTournamentStage.id.in_(unique_source_stage_ids))
        .order_by(DbTournamentStage.order_no.asc())
    ).all()
    if len(db_source_stages) != len(unique_source_stage_ids):
        return Err(
            gettext(
                'At least one of the configured source stages does not exist.'
            )
        )
    return Ok(list(db_source_stages))


def _source_stage_error(db_source_stage, message: str) -> Err:
    if message.endswith('is not fully completed yet.'):
        message = gettext(
            'is not fully completed yet. Complete all preliminary round '
            'matches first.'
        )
    return Err(
        gettext(
            'Source stage "%(name)s": %(message)s',
            name=db_source_stage.name,
            message=message,
        )
    )


def _participants_in_order(
    party_id: PartyID, participant_ids: list[ParticipantID]
) -> list[Participant]:
    participants_by_id = get_participants_by_ids(party_id, set(participant_ids))
    return [
        participants_by_id[participant_id]
        for participant_id in participant_ids
        if participant_id in participants_by_id
    ]
