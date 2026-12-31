"""
Crossing, subspace T2b: the drawing with a database. Every valid core ×
every number of participants from 2 to 64 and the boundary numbers up
to 512 × the seeding (none, the first half, all, all in reverse order)
× the check-in (nobody misses it, one entrant misses it).

A case registers the entrants, seeds them, goes live, ends the
check-in and generates every stage that draws from the whole field;
nothing is played. Expected (`formats.rst`, "Who takes part",
"Seeding", the formats):

-   the stages drawing from the field hold exactly the eligible
    entrants (ready, checked in if there is a check-in), nobody twice;
- whoever missed the check-in is marked as missed and not drawn;
-   manual seeds count from 1 without a gap; for the participants whose
    seed belongs to that run, a knockout stage gives the byes to the best
    seeds and pairs seed s with seed (bracket size + 1 − s), and a
    stage of groups deals them in snake order.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from functools import cache
import math
import re

from flask_babel import force_locale

from byceps.services.tournament.models import StageType, TournamentMode

from .cases import (
    Case,
    CHECKIN_ALL,
    CHECKIN_SOME_MISSED,
    default_switches,
    with_switches,
)
from .crossing import CrossCase, numbered
from .crossing_t2a_rules import snake_groups
from .crossing_t4 import ALL_COUNTS
from .driver_entry import (
    check_in,
    end_checkin,
    go_live,
    register_entrants,
    SEEDINGS,
    seed_entrants,
)
from .driver_play import _generate_next_stage
from .driver_setup import create_stages, create_tournament
from .expectations import bracket_size, fits_plan, KNOCKOUT_TYPES
from .formats import MAIN_STAGE_SIZE, PLANNER, valid_cores
from .invariant_parts import (
    played_stages,
    source_stage_ids,
    stage_participant_ids,
)
from .invariants import check_follow_up_participants
from .lifecycle import _snapshot, MESSAGE_LOCALE, Record
from .world import World


CHECKINS = (CHECKIN_ALL, CHECKIN_SOME_MISSED)
MAX_GENERATIONS = 8


@cache
def t2b_cases() -> tuple[CrossCase, ...]:
    rows = (
        {'core': core, 'count': count, 'seeding': seeding, 'checkin': checkin}
        for core in valid_cores()
        for count in ALL_COUNTS
        if fits_plan(core, count)
        for seeding in SEEDINGS
        for checkin in CHECKINS
    )
    return numbered('T2b', rows)


def lifecycle_case(case: CrossCase) -> Case:
    core = case['core']
    base = Case(
        layer='T2b', core=core, count=case['count'],
        switches=default_switches(core),
    )  # fmt: skip
    return with_switches(base, seeding=case['seeding'], checkin=case['checkin'])


def run_drawing(case: CrossCase, env) -> Record:
    with force_locale(MESSAGE_LOCALE):
        return _draw(lifecycle_case(case), env)


def _draw(case: Case, env) -> Record:
    party = env.make_party()
    tournament = create_tournament(case, party, env.admin)
    world = World(case=case, env=env, party=party, tournament=tournament)
    plan_late = (
        case.core.setup == PLANNER and case.core.mode == TournamentMode.ffa
    )
    if not plan_late:
        create_stages(world)
    register_entrants(world)
    seed_entrants(world)
    if plan_late:
        create_stages(world)
    check_in(world)
    if go_live(world):
        end_checkin(world)
        failed: set = set()
        for _ in range(MAX_GENERATIONS):
            if not _generate_next_stage(world, failed):
                break
    return _snapshot(world)


# --- checks ------------------------------------------------------------------


def drawing_violations(record: Record) -> dict[str, list[str]]:
    """The violations by check: errors of the steps (`inv0_lifecycle`),
    the drawn field (`inv4_follow_up_participants`), the check-in and
    the seeding (`t2b_drawing`)."""
    drawing = _missed_marks(record)
    for stage in played_stages(record):
        if source_stage_ids(stage, record):
            continue  # drawn from qualifiers, not from the field
        if stage.type in KNOCKOUT_TYPES:
            seeds = _run_of_seeds(record, stage)
            drawing += _knockout_seeding(record, stage, seeds)
    drawing += _group_dealing(record)
    return {
        'inv0_lifecycle': _unexpected_errors(record),
        'inv4_follow_up_participants': _follow_up(record),
        't2b_drawing': drawing,
    }


_TOO_FEW = re.compile(
    r'At least \d+ participants are required'
    r'|Too few qualified participants for this stage'
)


def _left(record: Record) -> int:
    """Entrants left for the drawing after the check-in."""
    return sum(1 for e in record.entrants if not e.missed_checkin)


def _unexpected_errors(record: Record) -> list[str]:
    """With one of two entrants missing the check-in, generating is
    refused as the guide says (fewer than two participants)."""
    if _left(record) >= 2:
        return list(record.errors)
    return [e for e in record.errors if not _TOO_FEW.search(e)]


def _follow_up(record: Record) -> list[str]:
    """Invariant 4 counts the qualifiers of a planned preliminary from
    the registrations; when the missed check-ins bring the field down to
    the size of the main stage, the builder leaves the preliminary out
    and the main stage takes the field directly."""
    violations = check_follow_up_participants(record)
    core = record.case.core
    shrunk = (
        core.setup == PLANNER
        and core.prelim is not None
        and _left(record) <= MAIN_STAGE_SIZE < record.case.count
    )
    if not shrunk:
        return violations
    return [v for v in violations if not v.endswith('qualifiers, expected 0')]


def _missed_marks(record: Record) -> list[str]:
    missed = {e.participant_id for e in record.entrants if e.missed_checkin}
    drawn = {pid for m in record.matches for pid in m.participant_ids}
    states = {p.id: p.checkin_state.value for p in record.participants}
    violations = [
        f'missed the check-in, but checkin state is {states.get(pid)}'
        for pid in missed
        if drawn and states.get(pid) != 'missed'
    ]
    if missed & drawn:
        violations.append('an entrant who missed the check-in was drawn')
    return violations


def _run_of_seeds(record: Record, stage) -> dict:
    """Participant → seed, for the seeds 1, 2, 3 … without a gap among
    the participants of the stage."""
    ids = set(stage_participant_ids(record, stage.id))
    by_seed = {
        p.seed: p.id for p in record.participants if p.id in ids and p.seed
    }
    run = {}
    seed = 1
    while seed in by_seed:
        run[by_seed[seed]] = seed
        seed += 1
    return run


def _knockout_seeding(record: Record, stage, seeds: dict) -> list[str]:
    ids = stage_participant_ids(record, stage.id)
    size = bracket_size(len(ids))
    first_round = min(m.round_no for m in record.matches_of(stage.id))
    first = [
        m
        for m in record.matches_of(stage.id)
        if m.round_no == first_round and m.participant_ids
    ]
    byes = {
        pid
        for m in first
        if len(m.participant_ids) == 1
        for pid in m.participant_ids
    }
    bye_count = size - len(ids)
    violations = []
    best = {pid for pid, seed in seeds.items() if seed <= bye_count}
    if not best <= byes:
        violations.append(
            f'{stage.name}: seeds {sorted(seeds[p] for p in best - byes)} '
            'got no bye'
        )
    for match in first:
        if len(match.participant_ids) == 2:
            violations += _pairing_violations(stage, match, seeds, size)
    return violations


def _pairing_violations(stage, match, seeds: dict, size: int) -> list[str]:
    violations = []
    a, b = (seeds.get(pid) for pid in match.participant_ids)
    known = [s for s in (a, b) if s is not None]
    for s in known:
        partner = size + 1 - s
        other = b if s == a else a
        if partner in seeds.values() and other != partner:
            violations.append(
                f'{stage.name}: seed {s} plays '
                f'{"an unseeded participant" if other is None else f"seed {other}"}, '
                f'expected seed {partner}'
            )
    return violations


def _group_dealing(record: Record) -> list[str]:
    """Builder groups (one stage per group) and hand-made group stages:
    the seeded participants sit in their snake group."""
    violations = []
    field_groups = [
        stage
        for stage in played_stages(record)
        if stage.type == StageType.round_robin_groups
        and not source_stage_ids(stage, record)
    ]
    for stage in field_groups:
        seeds = _run_of_seeds(record, stage)
        if len(seeds) < 2:
            continue
        violations += _same_group(record, stage, seeds)
    return violations


def _same_group(record: Record, stage, seeds: dict) -> list[str]:
    ids = stage_participant_ids(record, stage.id)
    pairs = {
        frozenset(m.participant_ids)
        for m in record.matches_of(stage.id)
        if len(m.participant_ids) == 2
    }
    group_count = _group_count(stage, len(ids))
    expected = snake_groups(len(ids), group_count)
    group_of = {s: i for i, group in enumerate(expected) for s in group}
    for pair in pairs:
        known = [seeds.get(pid) for pid in pair]
        if None in known:
            continue
        if group_of.get(known[0]) != group_of.get(known[1]):
            return [f'{stage.name}: seeds {sorted(known)} meet across groups']
    return []


def _group_count(stage, count: int) -> int:
    size = int((stage.settings or {}).get('group_size') or 4)
    return math.ceil(count / size)
