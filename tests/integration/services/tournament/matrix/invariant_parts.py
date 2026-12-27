"""
Helpers of the invariants: which stages were played, who played in
them, and what the format rules expect for them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from byceps.services.tournament.models import GrandFinal, Stage, StageType
from byceps.services.tournament.stage_grand_final import get_grand_final

from .cases import WITHDRAWN_BEFORE_START
from .expectations import (
    balanced_sizes,
    expected_played_matches,
    HAND_TOP_N,
    HAND_TOP_N_PER_GROUP,
    round_robin_group_sizes,
)
from .formats import MAIN_STAGE_SIZE, SWISS_THRESHOLD
from .lifecycle import MatchRow, Record


def played_stages(record: Record) -> list[Stage]:
    played_ids = {m.stage_id for m in record.matches if m.participant_ids}
    return [stage for stage in record.stages if stage.id in played_ids]


def stage_participant_ids(record: Record, stage_id) -> list:
    ids = []
    for match in sorted(
        record.matches_of(stage_id), key=lambda m: (m.round_no, m.match_no)
    ):
        ids.extend(pid for pid in match.participant_ids if pid not in ids)
    return ids


CONTAINER_KEYS = (
    'builder_materialized_group_stage_ids',
    'builder_materialized_stage_ids',
)


def source_stage_ids(stage: Stage, record: Record | None = None) -> list:
    """The source stages of a stage; with a record, a container of
    the stage builder stands for the stages it holds."""
    settings = stage.settings or {}
    if settings.get('participant_source_mode') not in {
        'stage_qualifiers',
        'stage_match_qualifiers',
    }:
        return []
    ids = [
        UUID(str(raw)) for raw in settings.get('qualifier_source_stage_ids', [])
    ]
    if record is None:
        return ids
    return [held for source_id in ids for held in _held(record, source_id)]


def _held(record: Record, stage_id) -> list:
    stage = next((s for s in record.stages if s.id == stage_id), None)
    settings = (stage.settings or {}) if stage is not None else {}
    for key in CONTAINER_KEYS:
        if settings.get(key):
            return [UUID(str(raw)) for raw in settings[key]]
    return [stage_id]


def eligible_participant_ids(record: Record) -> list:
    """The entrants that should be drawn into the first stage."""
    return [
        e.participant_id
        for e in record.entrants
        if e.ready
        and not e.missed_checkin
        and e.dropout != WITHDRAWN_BEFORE_START
    ]


def dropped_during_play(record: Record) -> set:
    """The entrants removed or disqualified after the start."""
    return {
        e.participant_id
        for e in record.entrants
        if e.dropout and e.dropout != WITHDRAWN_BEFORE_START
    }


def is_fixed_field_stage(stage: Stage) -> bool:
    """A group the stage builder split off the whole field."""
    return (stage.settings or {}).get('participant_source_mode') == (
        'builder_fixed_participants'
    )


# --- match counts -----------------------------------------------------


def expected_stage_matches(stage: Stage, matches: list[MatchRow]):
    ids = {pid for m in matches for pid in m.participant_ids}
    settings = stage.settings or {}
    if settings.get('round_count') and stage.type in {
        StageType.round_robin_groups,
        StageType.league,
    }:
        return None  # limited rounds: not everybody meets everybody
    if stage.type == StageType.round_robin_groups and settings.get(
        'group_count'
    ):
        sizes = balanced_sizes(len(ids), int(settings['group_count']))
        return {sum(k * (k - 1) // 2 for k in sizes)}
    return expected_played_matches(
        stage.type,
        len(ids),
        consolation_final=bool(settings.get('include_consolation_final', True)),
        max_players=int(settings.get('max_players_per_match') or 8),
        double_grand_final=get_grand_final(settings) == GrandFinal.double,
    )


def swiss_violations(
    stage: Stage, matches: list[MatchRow], dropped: frozenset = frozenset()
) -> list[str]:
    """Whoever reaches the threshold of wins or losses stops; nobody
    goes past it; the others play every round – except the dropped
    out, who are not paired any more."""
    threshold = int(stage.settings.get('swiss_threshold') or SWISS_THRESHOLD)
    rounds = 2 * threshold - 1
    wins, losses, games = _swiss_tally(matches)
    violations = []
    for pid in games:
        record = f'{wins[pid]}-{losses[pid]}'
        if wins[pid] > threshold or losses[pid] > threshold:
            violations.append(f'{stage.name}: {record} beyond threshold')
        elif (
            max(wins[pid], losses[pid]) < threshold
            and games[pid] < rounds
            and pid not in dropped
        ):
            violations.append(f'{stage.name}: stopped at {record}')
    return violations


def _swiss_tally(matches: list[MatchRow]) -> tuple[dict, dict, dict]:
    wins, losses, games = defaultdict(int), defaultdict(int), defaultdict(int)
    for match in matches:
        if not match.has_result:
            continue
        ids = match.participant_ids
        for pid in ids:
            games[pid] += 1
            if pid == match.winner_id or len(ids) < 2:
                wins[pid] += 1
            else:
                losses[pid] += 1
    return wins, losses, games


# --- qualifiers -------------------------------------------------------


def expected_follow_up_count(record: Record, stage: Stage) -> int | None:
    settings = stage.settings or {}
    sources = source_stage_ids(stage, record)
    source_sizes = [
        len(stage_participant_ids(record, source_id)) for source_id in sources
    ]
    if settings.get('participant_source_mode') == 'stage_match_qualifiers':
        selected = _top_per_match(record, sources, settings)
        return None if selected is None else len(selected)
    if settings.get('builder_kind') and settings.get('builder_role') == 'main':
        return MAIN_STAGE_SIZE if sum(source_sizes) > MAIN_STAGE_SIZE else None
    if settings.get('qualifier_selection_mode') == 'per_group':
        return sum(
            min(HAND_TOP_N_PER_GROUP, k)
            for size in source_sizes
            for k in round_robin_group_sizes(size)
        )
    return sum(min(HAND_TOP_N, size) for size in source_sizes)


def _top_per_match(record: Record, sources, settings) -> set | None:
    """The best of every match of the last played round of a source
    (whoever advanced in round 1 and dropped out in round 2 does not
    qualify); whoever dropped out leaves an
    empty place (nobody moves up). `None` if a match has no
    placements (decided by walkover)."""
    top_n = int(settings.get('qualifier_top_n_per_match') or 0)
    selected = set()
    for source_id in sources:
        matches = record.matches_of(source_id)
        played = [m.round_no for m in matches if m.has_result]
        last_round = max(played, default=None)
        for match in matches:
            if match.round_no != last_round:
                continue
            placements = match.ranking.get('placements') or {}
            if match.has_result and not placements:
                return None
            by_slot = dict(match.slots)
            ordered = sorted(
                (int(placement), by_slot.get(int(slot_no)))
                for slot_no, placement in placements.items()
            )
            selected.update(pid for _, pid in ordered[:top_n] if pid)
    return selected - dropped_during_play(record)
