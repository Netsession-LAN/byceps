"""
One complete lifecycle per case: create → register → check in → go live
→ generate and play every stage → close; then a snapshot of everything
the invariants look at. The snapshot is cached per case, so that the
invariants of a case are separate tests without repeating the run.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from flask_babel import force_locale
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import match_queries, tournament_queries
from byceps.services.tournament.blueprints.site.tournament_ranking import (
    compute_tournament_ranking,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentCoinLedgerEntry,
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    Participant,
    Stage,
    TournamentMode,
)

from .cases import Case
from .driver_entry import (
    check_in,
    end_checkin,
    go_live,
    pass_deadlines,
    register_entrants,
    seed_entrants,
)
from .driver_dropout import withdraw_before_start
from .driver_play import close, play_tournament
from .driver_setup import create_stages, create_tournament
from .formats import PLANNER
from .world import Entrant, Env, World


# Messages of refused steps are matched by the known findings in the
# language of the code.
MESSAGE_LOCALE = 'en'


@dataclass(frozen=True, kw_only=True)
class MatchRow:
    id: Any
    stage_id: Any
    round_no: int
    match_no: int
    state: str
    scheduled_at: Any
    settings: dict
    slots: tuple[tuple[int, Any], ...]  # (slot number, participant ID)
    winner_slot: int | None
    ranking: dict
    has_result: bool

    @property
    def participant_ids(self) -> list:
        return [pid for _, pid in self.slots if pid is not None]

    @property
    def winner_id(self):
        return next(
            (pid for no, pid in self.slots if no == self.winner_slot), None
        )


@dataclass(frozen=True, kw_only=True)
class Record:
    case: Case
    errors: tuple[str, ...]
    expected_errors: tuple[str, ...]
    transitions: frozenset[tuple[str, str]]
    statuses_seen: tuple[str, ...]
    final_status: str
    canceled_on_purpose: bool
    course_applied: bool
    stages: tuple[Stage, ...]
    matches: tuple[MatchRow, ...]
    participants: tuple[Participant, ...]
    entrants: tuple[Entrant, ...]
    ranking_rows: tuple[dict, ...]
    ranking_is_final: bool
    coin_deltas: dict  # user ID → {kind: sum}
    team_roles: frozenset[str]
    tournament: Any
    facts: frozenset[str]

    def matches_of(self, stage_id) -> list[MatchRow]:
        return [m for m in self.matches if m.stage_id == stage_id]


_RECORDS: dict[str, Record] = {}


def get_record(case: Case, env: Env) -> Record:
    record = _RECORDS.get(case.id)
    if record is None:
        record = run_lifecycle(case, env)
        _RECORDS[case.id] = record
    return record


def run_lifecycle(case: Case, env: Env) -> Record:
    """Run the lifecycle of a case without keeping its record."""
    with force_locale(MESSAGE_LOCALE):
        return _run(case, env)


def _run(case: Case, env: Env) -> Record:
    party = env.make_party()
    tournament = create_tournament(case, party, env.admin)
    world = World(case=case, env=env, party=party, tournament=tournament)
    world.statuses_seen.append('draft')
    plan_after_registration = (
        case.core.setup == PLANNER and case.core.mode == TournamentMode.ffa
    )
    if not plan_after_registration:
        create_stages(world)
    register_entrants(world)
    seed_entrants(world)
    pass_deadlines(world)
    withdraw_before_start(world)
    if plan_after_registration:
        create_stages(world)
    check_in(world)
    if go_live(world):
        end_checkin(world)
        play_tournament(world)
        close(world)
    return _snapshot(world)


def _snapshot(world: World) -> Record:
    db.session.expire_all()
    party_id, tournament_id = world.party_id, world.tournament_id
    ranking = compute_tournament_ranking(party_id, tournament_id)
    return Record(
        case=world.case,
        errors=tuple(world.errors),
        expected_errors=tuple(world.expected_errors),
        transitions=frozenset(world.transitions),
        statuses_seen=tuple(world.statuses_seen),
        final_status=db.session.get(DbTournament, tournament_id).status,
        canceled_on_purpose=world.canceled_on_purpose,
        course_applied=world.course_applied,
        stages=tuple(
            tournament_queries.get_stages_for_tournament(
                party_id, tournament_id
            )
        ),
        matches=tuple(_match_rows(world)),
        participants=tuple(
            tournament_queries.get_participants_for_tournament(
                party_id, tournament_id
            )
        ),
        entrants=tuple(world.entrants),
        ranking_rows=tuple(
            {
                'rank': row.get('rank'),
                'participant_id': row['participant'].id,
                'name': row['participant'].name,
            }
            for row in (ranking.rows if ranking.has_data else [])
        ),
        ranking_is_final=ranking.is_final,
        coin_deltas=_coin_deltas(world),
        team_roles=_team_roles(world),
        tournament=world.tournament,
        facts=frozenset(world.facts),
    )


def _match_rows(world: World) -> list[MatchRow]:
    db_matches = db.session.scalars(
        select(DbTournamentMatch).filter_by(tournament_id=world.tournament_id)
    ).all()
    slots_by_match_id = match_queries.get_match_slots(
        {m.id for m in db_matches}
    )
    results = {
        r.match_id: r
        for r in db.session.scalars(
            select(DbTournamentMatchResult).filter(
                DbTournamentMatchResult.match_id.in_([m.id for m in db_matches])
            )
        ).all()
    }
    return [
        _match_row(m, slots_by_match_id.get(m.id, []), results.get(m.id))
        for m in db_matches
    ]


def _match_row(db_match, slots, db_result) -> MatchRow:
    return MatchRow(
        id=db_match.id,
        stage_id=db_match.stage_id,
        round_no=db_match.round_no,
        match_no=db_match.match_no,
        state=db_match.state,
        scheduled_at=db_match.scheduled_at,
        settings=dict(db_match.settings_json or {}),
        slots=tuple(
            sorted((slot.slot_no, slot.participant_id) for slot in slots)
        ),
        winner_slot=db_result.winner_slot if db_result else None,
        ranking=dict(db_result.ranking_json or {}) if db_result else {},
        has_result=db_result is not None,
    )


def _coin_deltas(world: World) -> dict:
    deltas: dict = defaultdict(lambda: defaultdict(int))
    for entry in db.session.scalars(
        select(DbTournamentCoinLedgerEntry).filter_by(
            reference_type='tournament', reference_id=str(world.tournament_id)
        )
    ).all():
        deltas[entry.user_id][entry.kind] += entry.amount_delta
    return {user_id: dict(kinds) for user_id, kinds in deltas.items()}


def _team_roles(world: World) -> frozenset[str]:
    participant_ids = [e.participant_id for e in world.entrants if e.is_team]
    if not participant_ids:
        return frozenset()
    return frozenset(
        db.session.scalars(
            select(DbTournamentTeamMember.role).filter(
                DbTournamentTeamMember.participant_id.in_(participant_ids)
            )
        ).all()
    )
