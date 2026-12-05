"""
byceps.services.tournament.match_schedule_generated
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Scheduling freshly generated matches round by round.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select

from byceps.database import db

from .dbmodels import (
    DbTournamentMatch,
)
from .models import (
    MatchID,
    Stage,
)
from .stage_service import (
    get_stage_setting_int,
)


@dataclass(frozen=True, kw_only=True)
class _RoundTiming:
    match_duration_minutes: int | None
    max_matches_per_round: int | None
    break_between_rounds_minutes: int | None


def schedule_generated_matches(
    *,
    tournament_starts_at: datetime | None,
    stage: Stage,
    match_ids: list[MatchID],
    round_starts_at_by_round_no: dict[int, datetime] | None = None,
) -> None:
    if not match_ids:
        return

    round_starts_at_overrides = _get_round_starts_at_overrides(
        round_starts_at_by_round_no
    )

    timing = _get_round_timing(stage)

    db_matches_by_round_no = _get_db_matches_by_round_no(list(match_ids))
    if not db_matches_by_round_no:
        return

    if not _has_generated_match_schedule_basis(
        tournament_starts_at,
        round_starts_at_overrides,
        timing.match_duration_minutes,
    ):
        return

    _schedule_generated_rounds(
        db_matches_by_round_no,
        tournament_starts_at,
        round_starts_at_overrides,
        timing,
    )


def _get_round_timing(stage: Stage) -> _RoundTiming:
    return _RoundTiming(
        match_duration_minutes=get_stage_setting_int(
            stage.settings, 'match_duration_minutes', minimum=1
        ),
        max_matches_per_round=get_stage_setting_int(
            stage.settings, 'max_matches_per_round', minimum=1
        ),
        break_between_rounds_minutes=get_stage_setting_int(
            stage.settings,
            'break_between_rounds_minutes',
            minimum=0,
            fallback=0,
        ),
    )


def _get_round_starts_at_overrides(
    round_starts_at_by_round_no: dict[int, datetime] | None,
) -> dict[int, datetime]:
    return {
        round_no: starts_at
        for round_no, starts_at in (round_starts_at_by_round_no or {}).items()
        if round_no > 0
    }


def _has_generated_match_schedule_basis(
    tournament_starts_at: datetime | None,
    round_starts_at_overrides: dict[int, datetime],
    match_duration_minutes: int | None,
) -> bool:
    """Scheduling needs round start overrides, or both a tournament start
    and a match duration."""
    if round_starts_at_overrides:
        return True

    return (
        match_duration_minutes is not None and tournament_starts_at is not None
    )


def _schedule_generated_rounds(
    db_matches_by_round_no: dict[int, list[DbTournamentMatch]],
    tournament_starts_at: datetime | None,
    round_starts_at_overrides: dict[int, datetime],
    timing: _RoundTiming,
) -> None:
    match_duration_minutes = timing.match_duration_minutes
    round_starts_at = tournament_starts_at
    for round_no in sorted(db_matches_by_round_no.keys()):
        db_round_matches = db_matches_by_round_no[round_no]
        round_override_starts_at = round_starts_at_overrides.get(round_no)
        if round_override_starts_at is not None:
            round_starts_at = round_override_starts_at
        if round_starts_at is None:
            continue

        if match_duration_minutes is None:
            _schedule_round_matches_at_override(
                db_round_matches, round_override_starts_at, round_starts_at
            )
            continue

        wave_count = _schedule_round_matches_in_waves(
            db_round_matches,
            round_starts_at,
            match_duration_minutes=match_duration_minutes,
            max_matches_per_round=timing.max_matches_per_round,
        )

        round_starts_at += timedelta(
            minutes=(wave_count * match_duration_minutes)
            + timing.break_between_rounds_minutes
        )


def _schedule_round_matches_at_override(
    db_round_matches: list[DbTournamentMatch],
    round_override_starts_at: datetime | None,
    round_starts_at: datetime,
) -> None:
    """Without a match duration, only rounds with an explicit start time
    are scheduled."""
    if round_override_starts_at is None:
        return

    for db_match in db_round_matches:
        db_match.scheduled_at = round_starts_at


_MATCH_ID_CHUNK_SIZE = 10_000


def _get_db_matches_by_round_no(
    match_ids: list[MatchID],
) -> dict[int, list[DbTournamentMatch]]:
    # In chunks: a query takes at most 65,535 parameters, a large league
    # has more matches.
    db_matches = sorted(
        (
            db_match
            for start in range(0, len(match_ids), _MATCH_ID_CHUNK_SIZE)
            for db_match in db.session.scalars(
                select(DbTournamentMatch).filter(
                    DbTournamentMatch.id.in_(
                        match_ids[start : start + _MATCH_ID_CHUNK_SIZE]
                    )
                )
            )
        ),
        key=lambda db_match: (db_match.round_no, db_match.match_no),
    )

    db_matches_by_round_no: dict[int, list[DbTournamentMatch]] = defaultdict(
        list
    )
    for db_match in db_matches:
        db_matches_by_round_no[db_match.round_no].append(db_match)

    return db_matches_by_round_no


def _schedule_round_matches_in_waves(
    db_round_matches: list[DbTournamentMatch],
    round_starts_at: datetime,
    *,
    match_duration_minutes: int,
    max_matches_per_round: int | None,
) -> int:
    """Schedule the round's matches in waves of at most
    `max_matches_per_round` concurrent matches; return the number of waves."""
    max_concurrent_matches = max_matches_per_round or len(db_round_matches)

    wave_count = 0
    for index, db_match in enumerate(db_round_matches):
        wave_no = index // max_concurrent_matches
        db_match.scheduled_at = round_starts_at + timedelta(
            minutes=wave_no * match_duration_minutes
        )
        wave_count = max(wave_count, wave_no + 1)

    return wave_count
