"""
byceps.services.tournament.qualifier_ranking
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Qualifiers from a source stage: ranked participants per group or per match, and how many qualify.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.util.result import Err, Ok, Result

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentStage,
)
from .ffa_qualifiers import (
    get_ffa_single_elimination_qualifier_ids,
)
from .models import (
    MatchID,
    MatchState,
    ParticipantID,
    Stage,
    StageID,
    StageType,
    TournamentID,
)
from .qualifier_group_ranking import (
    get_ranked_participant_ids_by_group_for_stage as get_ranked_participant_ids_by_group_for_stage,
)
from .stage_builder_settings import (
    get_stage_builder_main_stage_size,
)


def get_ranked_participant_ids_by_match_for_stage(
    stage_id: StageID,
    tournament_id: TournamentID,
    *,
    top_n_per_match: int,
) -> Result[list[ParticipantID], str]:
    if top_n_per_match < 1:
        return Err(gettext('invalid top count per match.'))

    db_stage = db.session.get(DbTournamentStage, stage_id)
    if db_stage is None:
        return Err(gettext('does not exist.'))

    db_matches = db.session.scalars(
        select(DbTournamentMatch)
        .filter_by(stage_id=stage_id, tournament_id=tournament_id)
        .order_by(
            DbTournamentMatch.round_no.asc(),
            DbTournamentMatch.match_no.asc(),
        )
    ).all()
    matches_error = _get_stage_matches_not_rankable_error(db_matches)
    if matches_error is not None:
        return Err(matches_error)

    ranked_participant_ids = _collect_qualifier_ids_by_match(
        _matches_of_last_round(db_matches), top_n_per_match
    )
    if not ranked_participant_ids:
        return Err('contains no rankable participants.')

    return Ok(ranked_participant_ids)


def _matches_of_last_round(
    db_matches: list[DbTournamentMatch],
) -> list[DbTournamentMatch]:
    """Only the last round counts: whoever went on from an earlier round
    and dropped out later has not qualified."""
    last_round_no = max(db_match.round_no for db_match in db_matches)
    return [
        db_match
        for db_match in db_matches
        if db_match.round_no == last_round_no
    ]


def _get_stage_matches_not_rankable_error(
    db_matches: list[DbTournamentMatch],
) -> str | None:
    if not db_matches:
        return 'contains no generated matches yet.'

    if any(
        db_match.state != MatchState.completed.value for db_match in db_matches
    ):
        return 'is not fully completed yet.'

    return None


def _collect_qualifier_ids_by_match(
    db_matches: list[DbTournamentMatch], top_n_per_match: int
) -> list[ParticipantID]:
    db_slots = db.session.scalars(
        select(DbTournamentMatchSlot).filter(
            DbTournamentMatchSlot.match_id.in_(
                [db_match.id for db_match in db_matches]
            )
        )
    ).all()
    slots_by_match_id: dict[MatchID, list[DbTournamentMatchSlot]] = defaultdict(
        list
    )
    for db_slot in db_slots:
        slots_by_match_id[db_slot.match_id].append(db_slot)

    ranked_participant_ids: list[ParticipantID] = []
    for db_match in db_matches:
        ranked_participant_ids.extend(
            get_ffa_single_elimination_qualifier_ids(
                db_match.id,
                sorted(
                    slots_by_match_id.get(db_match.id, []),
                    key=lambda db_slot: db_slot.slot_no,
                ),
                top_n_per_match,
            )
        )

    return ranked_participant_ids


def get_effective_qualifier_top_n_for_source_stage(
    stage: Stage,
    db_source_stage: DbTournamentStage,
    tournament_id: TournamentID,
    *,
    selection_mode: str,
) -> Result[int, str]:
    if not (stage.settings or {}).get('builder_auto_qualifier_count'):
        return _get_configured_qualifier_top_n(stage)

    main_stage_size = get_stage_builder_main_stage_size(stage)
    if main_stage_size is None:
        return Err(gettext('Invalid main stage size in the stage builder.'))

    if selection_mode == 'per_stage':
        return Ok(main_stage_size)

    return _get_auto_qualifier_top_n_per_group(
        main_stage_size, db_source_stage, tournament_id
    )


def _get_configured_qualifier_top_n(stage: Stage) -> Result[int, str]:
    raw_top_n = (stage.settings or {}).get('qualifier_top_n', 1)
    try:
        top_n = int(raw_top_n)
    except TypeError, ValueError:
        return Err(gettext('Invalid top count for qualification.'))
    if top_n < 1 or top_n > 128:
        return Err(
            gettext(
                'The top count for qualification must be between 1 and 128.'
            )
        )
    return Ok(top_n)


def _get_auto_qualifier_top_n_per_group(
    main_stage_size: int,
    db_source_stage: DbTournamentStage,
    tournament_id: TournamentID,
) -> Result[int, str]:
    if db_source_stage.type != StageType.round_robin_groups.value:
        return Err(
            gettext(
                'Automatic qualifiers per group require a round robin group stage '
                'as source.'
            )
        )

    ranked_group_participant_ids_result = (
        get_ranked_participant_ids_by_group_for_stage(
            db_source_stage.id,
            tournament_id,
        )
    )
    if ranked_group_participant_ids_result.is_err():
        return Err(ranked_group_participant_ids_result.unwrap_err())

    ranked_groups = ranked_group_participant_ids_result.unwrap()
    return _divide_main_stage_size_among_groups(
        main_stage_size, len(ranked_groups)
    )


def _divide_main_stage_size_among_groups(
    main_stage_size: int, group_count: int
) -> Result[int, str]:
    if group_count < 1:
        return Err(gettext('contains no ranked groups.'))
    if main_stage_size % group_count != 0:
        return Err(
            gettext(
                'the qualifiers from the groups cannot be distributed evenly over '
                'the main stage size.'
            )
        )

    top_n = main_stage_size // group_count
    if top_n < 1:
        return Err(gettext('Invalid top count for qualification.'))

    return Ok(top_n)
