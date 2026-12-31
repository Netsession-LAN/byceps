"""
Crossing, subspace T2a: the engines without a database. Every stage type
× every number of participants from 2 to 1,024 × every value of its
settings in the range the stage form accepts.

Settings per type:

- single elimination: match for third place on, off
-   round robin groups: group size 2–64 (rounds not limited), and
    rounds 1–20 (default group size)
- league: rounds not limited, 1–20
-   Swiss: threshold 2, 3, 4 (the user guide knows only these three; the
    number of rounds follows from the threshold)
-   FFA simple, FFA single elimination, FlatOut 2: players per match
    2–64

The expected structure is written down from the user guide
(`formats.rst`), not taken from the engines; see `crossing_t2a_rules`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from functools import cache
from uuid import UUID

from byceps.services.tournament.engines.registry import find_stage_engine
from byceps.services.tournament.swiss_stage import (
    build_swiss_stage_generation_payload,
)
from byceps.services.tournament.models import (
    CheckinState,
    Participant,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    Stage,
    StageID,
    StageStatus,
    StageType,
    TournamentID,
)

from .crossing import CrossCase, numbered
from .crossing_t2a_rules import structure_violations


COUNTS = range(2, 1025)
ROUNDS = range(1, 21)
SIZES = range(2, 65)
UNLIMITED = None


def _settings_by_type() -> list[tuple[StageType, dict]]:
    plays_per_match = [{'max_players_per_match': m} for m in SIZES]
    return [
        *(
            (StageType.single_elimination, {'include_consolation_final': on})
            for on in (True, False)
        ),
        (StageType.double_elimination, {}),
        (StageType.double_elimination, {'grand_final': 'double'}),
        *((StageType.round_robin_groups, {'group_size': g}) for g in SIZES),
        *((StageType.round_robin_groups, {'round_count': r}) for r in ROUNDS),
        (StageType.league, {}),
        *((StageType.league, {'round_count': r}) for r in ROUNDS),
        *((StageType.swiss, {'swiss_threshold': t}) for t in (2, 3, 4)),
        *((StageType.ffa_simple, s) for s in plays_per_match),
        *((StageType.ffa_single_elimination, s) for s in plays_per_match),
        *((StageType.ffa_flatout2_single_elimination, s) for s in plays_per_match),
    ]  # fmt: skip


@cache
def t2a_cases() -> tuple[CrossCase, ...]:
    rows = (
        {'type': stage_type, 'settings': tuple(settings.items()), 'count': n}
        for stage_type, settings in _settings_by_type()
        for n in COUNTS
    )
    return numbered('T2a', rows)


def t2a_groups() -> list[tuple[CrossCase, ...]]:
    """The cases of one type and one setting value (all numbers of
    participants) form one test."""
    groups: dict[tuple, list[CrossCase]] = {}
    for case in t2a_cases():
        groups.setdefault((case['type'], case['settings']), []).append(case)
    return [tuple(cases) for cases in groups.values()]


def participant_ids(count: int) -> list[ParticipantID]:
    """IDs in seed order: seed `s` has the ID ending in `s`."""
    return [ParticipantID(UUID(int=seed)) for seed in range(1, count + 1)]


def seed_of(participant_id) -> int | None:
    return None if participant_id is None else participant_id.int


def run_case(case: CrossCase) -> tuple[str, list[str], list]:
    """Generate the stage; return the outcome, the violations of the
    expected structure, and the normalized structure."""
    stage_type, count = case['type'], case['count']
    stage = Stage(
        id=StageID(UUID(int=0)),
        tournament_id=TournamentID(UUID(int=0)),
        order_no=1,
        type=stage_type,
        name='Stage',
        settings=dict(case['settings']),
        status=StageStatus.draft,
    )
    result = _generate(stage, count)
    if result.is_err():
        message = result.unwrap_err()
        violations = structure_violations(
            stage_type, stage.settings, count, None
        )
        return f'refused: {message}', violations, ['refused', message]
    specs = result.unwrap()
    violations = structure_violations(stage_type, stage.settings, count, specs)
    return 'generated', violations, normalized(specs)


def _generate(stage: Stage, count: int):
    """The way the generation of the system goes for a stage of this
    type once its participants are loaded (Swiss: its own layout of
    rounds; all others: the engine)."""
    engine = find_stage_engine(stage.type)
    if stage.type != StageType.swiss:
        return engine.generate(stage, participant_ids(count))
    validation = engine.validate(stage, participant_ids(count))
    if validation.is_err():
        return validation
    payload = build_swiss_stage_generation_payload(
        tournament=None,
        stage=stage,
        engine=engine,
        participants=[_participant(pid) for pid in participant_ids(count)],
    )
    return payload.map(lambda p: p.match_specs)


def _participant(participant_id) -> Participant:
    return Participant(
        id=participant_id,
        tournament_id=TournamentID(UUID(int=0)),
        type=ParticipantType.user,
        user_id=None,
        name=f'Seed {participant_id.int}',
        logo_url=None,
        manager_user_id=None,
        checkin_state=CheckinState.pending,
        seed=participant_id.int,
        status=ParticipantStatus.ready,
    )


def normalized(specs) -> list:
    return [
        [
            spec.round_no,
            spec.match_no,
            spec.state,
            [
                [
                    slot.slot_no,
                    seed_of(slot.participant_id),
                    slot.source_match_no,
                    slot.source_outcome,
                ]
                for slot in spec.slots
            ],
        ]
        for spec in specs
    ]
