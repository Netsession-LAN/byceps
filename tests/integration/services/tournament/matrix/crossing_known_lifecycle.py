"""
Known deviations of the code in the subspaces T2b and T4 of the crossing
that the invariants 0–8 do not already name (their rules are in
`known_failures.py`), by finding. Same form as there: the check the
rule belongs to, the cases it applies to (from facts of the run), the
violation lines it explains.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import StageType

from .crossing_t4_checks import planned_preliminary_played
from .formats import PLANNER
from .invariant_parts import (
    dropped_during_play,
    eligible_participant_ids,
    expected_follow_up_count,
    played_stages,
    source_stage_ids,
    stage_participant_ids,
)
from .invariants import _champion
from .known_failures import KnownFailure
from .lifecycle import Record


_FREE_FOR_ALL_TYPES = frozenset(
    {
        StageType.ffa_simple,
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    }
)


def _champion_shares_the_top(record: Record) -> bool:
    """In a tournament of several free-for-all stages, the winner
    of the final is not alone on rank 1 (the ranking counts wins or
    points over all stages, so winners of earlier heats tie with it),
    and the order of the tie puts another one first."""
    stages = played_stages(record)
    if record.final_status != 'closed' or len(stages) < 2:
        return False
    if any(stage.type not in _FREE_FOR_ALL_TYPES for stage in stages):
        return False
    champion = _champion(record)
    rows = record.ranking_rows
    if champion is None or not rows or rows[0]['participant_id'] == champion:
        return False
    rank = {row['participant_id']: row['rank'] for row in rows}
    return sum(1 for r in rank.values() if r <= rank.get(champion, 0)) > 1


# PostgreSQL takes at most 65535 parameters in one query.
_QUERY_PARAMETER_LIMIT = 65535


def _builder_main_takes_the_rest(record: Record) -> bool:
    """After a played preliminary of the stage builder, dropouts
    brought the field down to the size of the main stage, and the main
    stage holds everyone left instead of the qualifiers."""
    if not _planned(record) or not planned_preliminary_played(record):
        return False
    dropped = dropped_during_play(record)
    if not dropped:
        return False
    last = max(played_stages(record), key=lambda stage: stage.order_no)
    left = set(eligible_participant_ids(record)) - dropped
    expected = expected_follow_up_count(record, last)
    return (
        expected is not None
        and len(left) > expected
        and set(stage_participant_ids(record, last.id)) == left
    )


def _planned(record: Record) -> bool:
    return record.case.core.setup == PLANNER


def _league_beyond_query_limit(record: Record) -> bool:
    """A league whose matches outnumber the parameters one
    database query can take."""
    count = record.case.playing_count
    from_field = any(
        stage.type == StageType.league and not source_stage_ids(stage, record)
        for stage in record.stages
    )
    return from_field and count * (count - 1) // 2 > _QUERY_PARAMETER_LIMIT


LEAGUE_QUERY_LIMIT = KnownFailure(
    finding='league-query-limit',
    invariant='inv0_lifecycle',
    summary=(
        'league-query-limit: a league of more than 362 participants cannot be generated: '
        'the timetable loads the new matches with one query of more than '
        '65535 parameters, which the database refuses '
        '(match_schedule_generated._get_db_matches_by_round_no); the guide '
        'sets no upper bound'
    ),
    applies=_league_beyond_query_limit,
    pattern=r'number of parameters must be between 0 and 65535',
)

KNOWN_T2B_DEVIATIONS: list[KnownFailure] = [LEAGUE_QUERY_LIMIT]

KNOWN_T4_DEVIATIONS: list[KnownFailure] = [
    LEAGUE_QUERY_LIMIT,
    KnownFailure(
        finding='builder-main-takes-rest',
        invariant='inv4_follow_up_participants',
        summary=(
            'builder-main-takes-rest: when dropouts bring the field down to the size of the '
            'main stage after the preliminary of the stage builder was '
            'played, the main stage takes everyone left instead of the '
            'qualifiers (formats.rst: the decision is made when the first '
            'stage is generated; generation_participants.'
            'is_builder_preliminary_skipped decides again)'
        ),
        applies=_builder_main_takes_the_rest,
        pattern=r'qualifiers, expected \d+$',
    ),
    KnownFailure(
        finding='ffa-final-winner-rank',
        invariant='inv5_ranking',
        summary=(
            'ffa-final-winner-rank: with several free-for-all stages, the '
            'winner of the final shares rank 1 with winners of earlier heats '
            '(the ranking counts wins or points over all stages; a '
            'participant may even play the last stage twice) and need not '
            'come first'
        ),
        applies=_champion_shares_the_top,
        pattern=r'^rank 1 is not the winner of the final$',
    ),
]
