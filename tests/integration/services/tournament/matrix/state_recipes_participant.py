"""
The participant level of the state tables (state × action): the world of a
cell with team `A` (captain `C`, member `M`, substitute `E`) in the
participant status and check-in state of the cell, and the request of
its action.

The status is set by the services where there is one (admin status
for `forming`, `ready` and `locked`; disqualification for `dropped`),
the check-in by the admin check-in. Every state of an `unreachable`
cell is written directly. `missed` comes from drawing the stage after the
check-in window (in the live situations of the check-in actions) and
is written directly elsewhere.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    participant_admin_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    ParticipantDisqualification,
    ParticipantStatus,
)

from tests.helpers import generate_token

from .permission_world import invite_code
from .state_world import build_situation, check_in_by_admin, write_times


ADMIN_SETTABLE = frozenset({'forming', 'ready', 'locked'})
# place of the action (in brackets in the variant) → situation
SITUATION_OF_PLACE = {
    'draft': 'draft_reg_open',
    'draft, before the roster lock': 'draft_reg_open',
    'playing': 'live_playing',
    'live, not drawn': 'live_checkin_open',
    'window open': 'live_checkin_open',
    'live, window closed': 'live_checkin_closed_not_drawn',
}
DRAWN_MISSED_ACTIONS = frozenset(
    {'admin.participant_set_checkin', 'site.check_in_participant'}
)
_PLACE = re.compile(r'\[([^\]]+)\]')


@dataclass(frozen=True, kw_only=True)
class Target:
    status: str
    checkin: str


def place_of(row: dict) -> str:
    return _PLACE.search(row['variant']).group(1)


def target_of(row: dict) -> Target:
    status, checkin = row['state'].split('|')
    return Target(status=status, checkin=checkin)


def build_cell_world(env, row: dict):
    """The world of the cell, with team `A` in the state of the cell."""
    place = place_of(row)
    world = build_situation(env.site_party, env.cast, SITUATION_OF_PLACE[place])
    target = target_of(row)
    if row['expected'] == 'unreachable':
        write_participant(world, target.status, target.checkin)
    elif target.checkin == 'missed' and row['action'] in DRAWN_MISSED_ACTIONS:
        _set_status(world, env.cast, target.status)
        _miss_by_drawing(world, env.cast, reopen=place == 'window open')
    else:
        _set_checkin(world, env.cast, target.checkin)
        _set_status(world, env.cast, target.status)
    db.session.expire_all()
    return world


# --- reading and writing team A -------------------------------------------------


def team_id(world):
    return world.participant_ids['A']


def participant(world) -> DbTournamentParticipant:
    db.session.expire_all()
    return db.session.get(DbTournamentParticipant, team_id(world))


def member_ids(world) -> set:
    return set(
        db.session.scalars(
            select(DbTournamentTeamMember.user_id).filter_by(
                participant_id=team_id(world)
            )
        )
    )


def is_placed(world) -> bool:
    return (
        db.session.scalar(
            select(DbTournamentMatchSlot.id)
            .filter_by(participant_id=team_id(world))
            .limit(1)
        )
        is not None
    )


def write_participant(world, status: str, checkin: str) -> None:
    db.session.execute(
        update(DbTournamentParticipant)
        .filter_by(id=team_id(world))
        .values(status=status, checkin_state=checkin)
    )
    db.session.commit()


# --- bringing team A into the state ---------------------------------------------


def _set_status(world, cast, status: str) -> None:
    party_id, tournament_id = world.party.id, world.team.id
    if status in ADMIN_SETTABLE:
        participant_admin_service.set_participant_status(
            party_id,
            tournament_id,
            team_id(world),
            ParticipantStatus(status),
            cast.admin,
        ).unwrap()
    elif status == 'dropped':
        participant_admin_service.disqualify_participant(
            party_id,
            tournament_id,
            team_id(world),
            cast.admin,
            ParticipantDisqualification(
                reason_code='rules_violation', comment='State of the cell'
            ),
        ).unwrap()
    else:  # no service sets it
        current = participant(world).checkin_state
        write_participant(world, status, current)


def _set_checkin(world, cast, checkin: str) -> None:
    if checkin == 'checked_in':
        _admin_check_in(world, cast, team_id(world))
    elif checkin == 'missed':
        write_participant(world, participant(world).status, 'missed')


def _admin_check_in(world, cast, participant_id) -> None:
    check_in_by_admin(world.party.id, world.team, participant_id, cast.admin)


def _miss_by_drawing(world, cast, *, reopen: bool) -> None:
    """Check the other teams in, close the window and draw: team A (still
    pending) has missed the check-in. Reopen the window afterwards if
    the action needs it open."""
    for key in ('X', 'F', 'Y'):
        _admin_check_in(world, cast, world.participant_ids[key])
    write_times(world.team, checkin_open_at=-2, checkin_close_at=-1)
    match_generation.generate_stage_matches(
        world.party.id, world.team.id, team_stage_id(world), cast.admin
    ).unwrap()
    if reopen:
        write_times(world.team, checkin_open_at=-1, checkin_close_at=1)
    assert participant(world).checkin_state == 'missed'


def team_stage_id(world):
    stages = tournament_queries.get_stages_for_tournament(
        world.party.id, world.team.id
    )
    return stages[0].id


def check_in_others(world, cast) -> None:
    for key in ('X', 'F', 'Y'):
        _admin_check_in(world, cast, world.participant_ids[key])


def new_name() -> str:
    return 'Renamed ' + generate_token(6)


def current_invite_code(world) -> str:
    return invite_code(team_id(world))
