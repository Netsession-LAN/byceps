"""
The tournaments, objects and users the permission matrix (permission tables)
sends its requests against.

Users of the roles are created once per module (`Cast`); tournaments
and objects anew for every cell that may change something.

Site: a solo tournament (solo participant `S` against the opponent
`O`) and a team tournament with four teams – `A` (captain `C`, member
`M`, substitute `E`), `X`, `F` (the other captain) and `Y`; `A` plays
`X`, `F` plays `Y`. Admin: a team tournament of two teams with one
match, and a second tournament of the same party for the IDs of
another tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    match_queries,
    registration_service,
    seed_service,
    stage_service,
    team_captain_service,
    team_invite_service,
    tournament_admin_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TeamMemberRole,
    TournamentMode,
)
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .permission_objects import party_objects, prize_id


DRAFT, CHECKIN, PLAYING = 'draft', 'checkin', 'playing'
TEAM_SIZE = 2
SUBSTITUTES = 2  # room for one more in team A (add a member)
HOUR = timedelta(hours=1)
SEEDS = {'A': 1, 'F': 2, 'Y': 3, 'X': 4}  # in order; pairs 1–4, 2–3


@dataclass(frozen=True, kw_only=True)
class Cast:
    """Users per role, and the further players of the teams."""

    admin: Any
    roles: dict[str, Any]
    players: dict[str, Any]  # x1, x2, f2, y1, y2, newcomer


@dataclass
class SiteWorld:
    party: Any
    solo: Any
    team: Any
    matches: dict[str, Any] = field(default_factory=dict)
    participant_ids: dict[str, Any] = field(default_factory=dict)
    invite_code: str = ''

    @property
    def tournament_ids(self) -> set:
        return {self.solo.id, self.team.id}

    @property
    def party_ids(self) -> set:
        return {self.party.id}


@dataclass
class AdminWorld:
    party: Any
    tournament: Any
    ids: dict[str, Any]  # route parameter → ID in the own tournament
    other_ids: dict[str, Any]  # … of another tournament or party
    tournament_ids: set
    party_ids: set


# --- building blocks ---------------------------------------------------------


def create_tournament(party, admin, mode: RegistrationMode):
    team = mode != RegistrationMode.solo
    now = datetime.utcnow()
    return tournament_service.create_tournament(
        party.id,
        'permission-' + generate_token(8).lower(),
        admin,
        TournamentFieldValues(
            title='Permission ' + generate_token(6),
            mode=TournamentMode.duel,
            registration_mode=mode,
            team_size=TEAM_SIZE if team else None,
            substitute_count=SUBSTITUTES if team else None,
            registration_deadline=now + 2 * HOUR,
            roster_lock_at=now + 3 * HOUR,
            starts_at=now + 4 * HOUR,
        ),
    ).unwrap()


def open_checkin_window(tournament) -> None:
    """Registration over, roster locked, check-in window open – as if
    the clock had moved on (written directly)."""
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .filter_by(id=tournament.id)
        .values(
            registration_deadline=now - 2 * HOUR,
            roster_lock_at=now - 2 * HOUR,
            checkin_open_at=now - HOUR,
            checkin_close_at=now + HOUR,
        )
    )
    db.session.commit()


def form_team(party, tournament, captain, members, substitute=None):
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Team ' + generate_token(6)
    ).unwrap()
    for member in [*members, *([substitute] if substitute else [])]:
        team_invite_service.join_team_by_invite_code(
            party.id, tournament.id, invite_code(team.id), member
        ).unwrap()
    if substitute is not None:
        # No code path writes the substitute role (N8); written directly.
        db.session.execute(
            update(DbTournamentTeamMember)
            .filter_by(participant_id=team.id, user_id=substitute.id)
            .values(role=TeamMemberRole.substitute.value)
        )
        db.session.commit()
    return team


def invite_code(participant_id) -> str:
    return db.session.scalar(
        select(DbTournamentParticipant.invite_code).filter_by(id=participant_id)
    )


def assign_referees(party, tournament, users, admin) -> None:
    tournament_admin_service.set_tournament_admin_user_ids(
        party.id, tournament.id, {user.id for user in users}, admin
    ).unwrap()


def go_live(party, tournament, admin, *, generate: bool):
    stage = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Stage',
            settings={
                'result_report_mode': RESULT_REPORT_MODE_BOTH_MUST_CONFIRM
            },
        ),
        admin,
    ).unwrap()
    tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin
    ).unwrap()
    if generate:
        match_generation.generate_stage_matches(
            party.id, tournament.id, stage.id, admin
        ).unwrap()
    return stage


def match_of(party, tournament, participant_id):
    db.session.expire_all()
    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    slots = match_queries.get_match_slots({match.id for match in matches})
    for match in sorted(matches, key=lambda m: (m.round_no, m.match_no)):
        if participant_id in {s.participant_id for s in slots[match.id]}:
            return match
    raise AssertionError('participant has no match')


# --- site -------------------------------------------------------------------


def build_site_world(party, cast: Cast, phase: str) -> SiteWorld:
    admin = cast.admin
    world = SiteWorld(
        party=party,
        solo=create_tournament(party, admin, RegistrationMode.solo),
        team=create_tournament(party, admin, RegistrationMode.team),
    )
    _enter_solo(world, cast.roles)
    _enter_teams(world, cast, complete=phase != DRAFT)
    for tournament in (world.solo, world.team):
        referee = cast.roles['referee_not_participating']
        assign_referees(party, tournament, [referee], admin)
        if phase == CHECKIN:
            open_checkin_window(tournament)
        if phase != DRAFT:
            go_live(party, tournament, admin, generate=phase == PLAYING)
    if phase == PLAYING:
        _find_matches(world)
    return world


def _enter_solo(world: SiteWorld, roles) -> None:
    for key, role in (
        ('S', 'solo_participant'),
        ('O', 'opponent_in_same_match'),
    ):
        participant = registration_service.register_user(
            world.party.id, world.solo.id, roles[role]
        ).unwrap()
        world.participant_ids[key] = participant.id


def _team_line_up(cast: Cast, *, complete: bool) -> dict:
    roles, players = cast.roles, cast.players
    return {
        'A': (roles['captain'], [roles['team_member']], roles['substitute']),
        'X': (players['x1'], [players['x2']], None),
        'F': (roles['captain_of_other_team'], [players['f2']], None),
        'Y': (players['y1'], [players['y2']] if complete else [], None),
    }


def _enter_teams(world: SiteWorld, cast: Cast, *, complete: bool) -> None:
    party, tournament = world.party, world.team
    for key, (captain, members, substitute) in _team_line_up(
        cast, complete=complete
    ).items():
        team = form_team(party, tournament, captain, members, substitute)
        world.participant_ids[key] = team.id
        if complete:
            team_captain_service.set_managed_team_ready_state(
                party.id, tournament.id, team.id, captain, ready=True
            ).unwrap()
    world.invite_code = invite_code(world.participant_ids['Y'])
    if complete:
        for key, seed in SEEDS.items():
            seed_service.set_participant_seed(
                party.id,
                tournament.id,
                world.participant_ids[key],
                seed,
                cast.admin,
            ).unwrap()


def _find_matches(world: SiteWorld) -> None:
    ids = world.participant_ids
    world.matches['solo'] = match_of(world.party, world.solo, ids['S'])
    world.matches['team'] = match_of(world.party, world.team, ids['A'])
    team_slots = match_queries.get_match_slots({world.matches['team'].id})
    in_match = {s.participant_id for s in team_slots[world.matches['team'].id]}
    assert ids['F'] not in in_match, 'team A must not play team F'


# --- admin ------------------------------------------------------------------


def build_admin_world(parties, cast: Cast, referees: dict) -> AdminWorld:
    party, other_party = parties
    own = _admin_tournament(party, cast, referees['own'])
    other = _admin_tournament(party, cast, referees['other'])
    foreign_objects = party_objects(other_party, cast.admin)
    return AdminWorld(
        party=party,
        tournament=own['tournament'],
        ids={
            'party_id': party.id,
            **_route_ids(own),
            **party_objects(party, cast.admin),
            'slot_no': 1,
            'section_name': 'general',
        },
        other_ids={
            'party_id': other_party.id,
            **_route_ids(other),
            **foreign_objects,
        },
        tournament_ids={own['tournament'].id, other['tournament'].id},
        party_ids={party.id, other_party.id},
    )


def _route_ids(entry: dict) -> dict:
    return {
        'tournament_id': entry['tournament'].id,
        'stage_id': entry['stage'].id,
        'match_id': entry['match'].id,
        'participant_id': entry['team'].id,
        'member_user_id': entry['member'].id,
        'prize_id': prize_id(entry['tournament']),
    }


def _admin_tournament(party, cast: Cast, referees) -> dict:
    players = cast.players
    tournament = create_tournament(party, cast.admin, RegistrationMode.team)
    teams = []
    for captain, member in (
        (players['x1'], players['x2']),
        (players['y1'], players['y2']),
    ):
        team = form_team(party, tournament, captain, [member])
        team_captain_service.set_managed_team_ready_state(
            party.id, tournament.id, team.id, captain, ready=True
        ).unwrap()
        teams.append(team)
    assign_referees(party, tournament, referees, cast.admin)
    stage = go_live(party, tournament, cast.admin, generate=True)
    return {
        'tournament': tournament,
        'stage': stage,
        'team': teams[0],
        'member': players['x2'],
        'match': match_of(party, tournament, teams[0].id),
    }
