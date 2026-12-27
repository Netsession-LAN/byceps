"""
The tournaments of the state tables, match level: one solo tournament per type
family (knockout, table, Swiss, free-for-all, FlatOut 2) and result
report mode, with the stage set up so that every match state of the
target table can be reached, and the match the action goes to.

Families: knockout of four (two semifinals, the final); a league of
three (every round has a bye match, which waits for a second
participant); Swiss of four (threshold two; the second round waits
for the first); free-for-all knockout of six (two heats of three, the
final); FlatOut 2 by hand (one race of all four, or a race of three
and one waiting for players; for a played successor a second stage
of the two best).

Where a report mode cannot be set through the stage service (free-for-
all stages run with admins only), it is written directly.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    registration_service,
    stage_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
    DbTournamentStage,
)
from byceps.services.tournament.generation_participants import (
    get_stage_generation_participants,
)
from byceps.services.tournament.match_generation import (
    StageMatchGenerationOptions,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_ADMIN_ONLY,
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
    RESULT_REPORT_MODE_LOSER_CAN_REPORT,
    RESULT_REPORT_MODE_WINNER_CAN_REPORT,
    get_stage_result_report_mode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .driver_flatout2 import RACE
from .permission_world import HOUR


FAMILY_STAGE_TYPES = {
    'ko': StageType.single_elimination,
    'table': StageType.league,
    'swiss': StageType.swiss,
    'ffa': StageType.ffa_single_elimination,
    'flatout2': StageType.ffa_flatout2_single_elimination,
}
FREE_FOR_ALL = frozenset({'ffa', 'flatout2'})
PLAYER_COUNTS = {'ko': 4, 'table': 3, 'swiss': 4, 'ffa': 6, 'flatout2': 4}
REPORT_MODES = {
    'both_confirm': RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
    'winner_reports': RESULT_REPORT_MODE_WINNER_CAN_REPORT,
    'loser_reports': RESULT_REPORT_MODE_LOSER_CAN_REPORT,
    'admin_only': RESULT_REPORT_MODE_ADMIN_ONLY,
}
FAMILY_SETTINGS = {
    'ko': {'include_consolation_final': False},
    'table': {},
    'swiss': {'swiss_threshold': 2},
    'ffa': {'max_players_per_match': 3},
    'flatout2': {'max_players_per_match': 8},
}
FLATOUT2_QUALIFIERS = 2
# The users of the cast that hold a ticket and may play.
PLAYING_ROLES = (
    'solo_participant', 'opponent_in_same_match', 'captain', 'team_member',
    'substitute', 'captain_of_other_team', 'ticket_not_in_tournament',
)  # fmt: skip


@dataclass
class MatchWorld:
    party: Any
    tournament: Any
    family: str
    mode: str
    admin: Any
    stages: list = field(default_factory=list)
    users: dict = field(default_factory=dict)  # participant ID → user
    target_id: Any = None
    dropped_id: Any = None  # participant disqualified on the way

    @property
    def tournament_ids(self) -> set:
        return {self.tournament.id}

    @property
    def party_ids(self) -> set:
        return {self.party.id}

    @property
    def is_ffa(self) -> bool:
        return self.family in FREE_FOR_ALL

    def matches(self, stage_index: int = 0) -> list:
        db.session.expire_all()
        return list(
            db.session.scalars(
                select(DbTournamentMatch)
                .filter_by(stage_id=self.stages[stage_index].id)
                .order_by(
                    DbTournamentMatch.round_no, DbTournamentMatch.match_no
                )
            )
        )

    def match(self, match_id=None):
        db.session.expire_all()
        return db.session.get(DbTournamentMatch, match_id or self.target_id)

    def slots(self, match_id=None) -> list:
        db.session.expire_all()
        return list(
            db.session.scalars(
                select(DbTournamentMatchSlot)
                .filter_by(match_id=match_id or self.target_id)
                .order_by(DbTournamentMatchSlot.slot_no)
            )
        )

    def occupied(self, match_id=None) -> list:
        return [s for s in self.slots(match_id) if s.participant_id]

    def result(self, match_id=None):
        db.session.expire_all()
        return db.session.scalar(
            select(DbTournamentMatchResult).filter_by(
                match_id=match_id or self.target_id
            )
        )

    def user_in_slot(self, slot_no: int, match_id=None):
        for slot in self.slots(match_id):
            if slot.slot_no == slot_no and slot.participant_id:
                return self.users[slot.participant_id]
        return None

    def outsider(self, match_id=None):
        """A participant of the tournament who does not play the match."""
        playing = {s.participant_id for s in self.occupied(match_id)}
        return next(
            user for pid, user in self.users.items() if pid not in playing
        )


def playing_users(cast) -> list:
    return [cast.roles[role] for role in PLAYING_ROLES] + list(
        cast.players.values()
    )


# --- building --------------------------------------------------------------


def build_world(env, family: str, mode: str, *, stages: int = 1):
    """The tournament of the family with the report mode, live; its
    stages are not generated yet (`generate`)."""
    cast = env.cast
    world = MatchWorld(
        party=env.site_party,
        tournament=_create_tournament(env.site_party, cast.admin, family),
        family=family,
        mode=mode,
        admin=cast.admin,
    )
    world.stages.append(_create_stage(world, {}))
    if stages == 2:
        world.stages.append(_create_stage(world, _qualifier_source(world)))
    for user in playing_users(cast)[: PLAYER_COUNTS[family]]:
        participant = registration_service.register_user(
            world.party.id, world.tournament.id, user
        ).unwrap()
        world.users[participant.id] = user
    tournament_lifecycle_service.publish_tournament(
        world.party.id, world.tournament.id, cast.admin
    ).unwrap()
    for stage in world.stages:
        write_report_mode(stage, mode)
    return world


def _create_tournament(party, admin, family: str):
    now = datetime.utcnow()
    return tournament_service.create_tournament(
        party.id,
        'state-match-' + generate_token(8).lower(),
        admin,
        TournamentFieldValues(
            title='State match ' + generate_token(6),
            mode=TournamentMode.ffa
            if family in FREE_FOR_ALL
            else TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
            registration_deadline=now + 2 * HOUR,
            roster_lock_at=now + 3 * HOUR,
            starts_at=now + 4 * HOUR,
        ),
    ).unwrap()


def _create_stage(world: MatchWorld, extra: dict):
    settings = {
        'result_report_mode': REPORT_MODES[world.mode],
        **FAMILY_SETTINGS[world.family],
        **extra,
    }
    return stage_service.create_stage(
        world.party.id,
        world.tournament.id,
        stage_service.StageDetails(
            type=FAMILY_STAGE_TYPES[world.family],
            name=f'Stage {len(world.stages) + 1}',
            settings=settings,
        ),
        world.admin,
    ).unwrap()


def _qualifier_source(world: MatchWorld) -> dict:
    return {
        'participant_source_mode': 'stage_qualifiers',
        'qualifier_source_stage_ids': [str(world.stages[0].id)],
        'qualifier_selection_mode': 'per_stage',
        'qualifier_top_n': FLATOUT2_QUALIFIERS,
    }


def write_report_mode(stage, mode: str) -> None:
    """Set the report mode where the stage service did not take it
    (free-for-all stages)."""
    db_stage = db.session.get(DbTournamentStage, stage.id)
    wanted = REPORT_MODES[mode]
    if get_stage_result_report_mode(db_stage.settings_json) == wanted:
        return
    db_stage.settings_json = {
        **db_stage.settings_json,
        'result_report_mode': wanted,
    }
    db.session.commit()


# --- generating ------------------------------------------------------------


def generate(world: MatchWorld, stage_index: int = 0, sizes=None) -> list:
    """Generate the stage; a FlatOut 2 stage by hand, its participants
    split into races of the sizes given (all in one by default)."""
    stage = world.stages[stage_index]
    options = None
    if world.family == 'flatout2':
        options = _flatout2_options(world, stage, sizes)
    match_generation.generate_stage_matches(
        world.party.id, world.tournament.id, stage.id, world.admin, options
    ).unwrap()
    return world.matches(stage_index)


def _flatout2_options(world: MatchWorld, stage, sizes):
    participants = get_stage_generation_participants(
        world.party.id, world.tournament.id, stage.id
    ).unwrap()
    ids = [str(participant.id) for participant in participants]
    sizes = sizes or [len(ids)]
    blueprints, match_settings, offset = {}, {}, 0
    for match_no, size in enumerate(sizes, start=1):
        match_ids = ids[offset : offset + size]
        offset += size
        host_id = match_ids[0] if match_ids else None
        blueprints[f'1:{match_no}'] = {
            'participant_ids': match_ids,
            'host_participant_id': host_id,
        }
        match_settings[(1, match_no)] = {
            'host_participant_id': host_id,
            'flatout2_races': [RACE],
        }
    rounds = [{'round_no': 1, 'match_count': len(sizes), 'races': [RACE]}]
    return StageMatchGenerationOptions(
        stage_settings_patch={
            'flatout2_manual_stage': True,
            'round_count': 1,
            'flatout2_rounds': rounds,
            'flatout2_match_blueprints': blueprints,
        },
        match_settings_by_round_and_match_no=match_settings,
    )


# --- written directly ----------------------------------------------------


def write_match(match_id, **values) -> None:
    db.session.execute(
        update(DbTournamentMatch).filter_by(id=match_id).values(**values)
    )
    db.session.commit()


def write_slot(match_id, slot_no: int, participant_id) -> None:
    db.session.execute(
        update(DbTournamentMatchSlot)
        .filter_by(match_id=match_id, slot_no=slot_no)
        .values(participant_id=participant_id)
    )
    db.session.commit()
