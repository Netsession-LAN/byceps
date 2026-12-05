"""
byceps.services.tournament.result_deletion_blockers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Finding what blocks the deletion of a match result (results in
downstream matches, and for FlatOut 2 in the races of the following
stage, which takes its participants from the qualifiers of this one).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db

from .dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
    DbTournamentStage,
)
from .models import (
    MatchID,
    StageID,
    StageType,
)


def _get_delete_blocker_error(match_id: MatchID) -> str | None:
    blocking_match_id = find_match_result_delete_blocker(match_id)
    if blocking_match_id is None:
        return None

    db_blocking_match = db.session.get(DbTournamentMatch, blocking_match_id)
    if db_blocking_match is None:
        return gettext(
            'The result cannot be deleted because a follow-up match already '
            'has a reported result.'
        )

    return gettext(
        'The result cannot be deleted because a follow-up match '
        '(round %(round_no)s, match %(match_no)s) already has a reported result.',
        round_no=db_blocking_match.round_no,
        match_no=db_blocking_match.match_no,
    )


def find_match_result_delete_blocker(
    match_id: MatchID, *, visited: set[MatchID] | None = None
) -> MatchID | None:
    if visited is None:
        visited = set()
        follow_up_blocker = find_follow_up_stage_blocker(match_id)
        if follow_up_blocker is not None:
            return follow_up_blocker

    source_slot = db.session.scalar(
        select(DbTournamentMatchSlot).filter_by(match_id=match_id, slot_no=1)
    )
    if source_slot is None:
        return None

    downstream_match_ids = _get_downstream_match_ids(source_slot)

    for downstream_match_id in sorted(downstream_match_ids):
        blocking_match_id = _find_delete_blocker_from_downstream_match(
            downstream_match_id, visited
        )
        if blocking_match_id is not None:
            return blocking_match_id

    return None


def _get_downstream_match_ids(
    source_slot: DbTournamentMatchSlot,
) -> set[MatchID]:
    return {
        downstream_match_id
        for downstream_match_id in db.session.scalars(
            select(DbTournamentMatchSlot.match_id).filter_by(
                source_match_slot_id=source_slot.id
            )
        ).all()
    }


def _find_delete_blocker_from_downstream_match(
    downstream_match_id: MatchID, visited: set[MatchID]
) -> MatchID | None:
    """Return the downstream match itself if a user reported its result,
    else search further downstream (unless already visited)."""
    if downstream_match_id in visited:
        return None

    visited.add(downstream_match_id)
    db_result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=downstream_match_id)
    )
    if db_result is None:
        return None

    if db_result.submitted_by_user_id is not None:
        return downstream_match_id

    return find_match_result_delete_blocker(
        downstream_match_id, visited=visited
    )


def find_follow_up_stage_blocker(match_id: MatchID) -> MatchID | None:
    """Return a reported race of a FlatOut 2 stage that takes its
    participants from the stage of this FlatOut 2 race, if there is one."""
    db_match = db.session.get(DbTournamentMatch, match_id)
    if db_match is None:
        return None
    db_stage = db.session.get(DbTournamentStage, db_match.stage_id)
    if (
        db_stage is None
        or db_stage.type != StageType.ffa_flatout2_single_elimination.value
    ):
        return None

    follow_up_stage_ids = _find_follow_up_stage_ids(db_stage)
    if not follow_up_stage_ids:
        return None

    return db.session.scalar(
        select(DbTournamentMatch.id)
        .join(
            DbTournamentMatchResult,
            DbTournamentMatchResult.match_id == DbTournamentMatch.id,
        )
        .filter(DbTournamentMatch.stage_id.in_(follow_up_stage_ids))
        .filter(DbTournamentMatchResult.submitted_by_user_id.is_not(None))
        .order_by(DbTournamentMatch.round_no, DbTournamentMatch.match_no)
        .limit(1)
    )


def _find_follow_up_stage_ids(db_stage: DbTournamentStage) -> list[StageID]:
    db_stages = db.session.scalars(
        select(DbTournamentStage).filter_by(
            tournament_id=db_stage.tournament_id
        )
    ).all()
    stage_id = str(db_stage.id)
    return [
        db_other.id
        for db_other in db_stages
        if stage_id
        in {
            str(source_id)
            for source_id in (db_other.settings_json or {}).get(
                'qualifier_source_stage_ids', []
            )
        }
    ]
