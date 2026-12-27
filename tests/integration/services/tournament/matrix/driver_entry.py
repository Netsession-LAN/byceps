"""
Lifecycle driver, part 2: registrations (solo, teams, by the admin),
check-in and going live.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from contextlib import nullcontext
from datetime import datetime, timedelta
from unittest.mock import patch

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    checkin_service,
    participant_admin_addition,
    registration_service,
    seed_service,
    team_captain_service,
    team_invite_service,
    tournament_lifecycle_service,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import RegistrationMode

from tests.helpers import generate_token

from tests.integration.services.tournament.service_test_helpers import (
    _invite_code,
)
from .cases import CHECKIN_OFF, CHECKIN_SOME_MISSED
from .expectations import participant_limit_for
from .formats import can_start_by_rule
from .world import Entrant, World


def register_entrants(world: World) -> None:
    """Register `count` ready entrants; with `not_ready_team`, one more
    team that never gets complete."""
    world.ticket_category = world.env.make_ticket_category(
        world.party_id, 'Matrix-' + generate_token()
    )
    count = world.case.count
    for index in range(count):
        if _registers_as_team(world):
            entrant = _register_team(world, complete=True)
        else:
            entrant = _register_solo(world, by_admin=index == count - 1)
        if entrant is not None:
            world.entrants.append(entrant)
    if world.case.switches.not_ready_team:
        entrant = _register_team(world, complete=False)
        if entrant is not None:
            world.entrants.append(entrant)
    if count == participant_limit_for(count, world.case.core):
        _expect_full(world)


def _registers_as_team(world: World) -> bool:
    return world.case.switches.entry.mode == RegistrationMode.team


def _new_player(world: World):
    player = world.env.make_user('Mx' + generate_token())
    ticket = ticket_creation_service.create_ticket(
        world.ticket_category, player
    )
    assert ticket_user_management_service.appoint_user(
        ticket.id, player, player
    ).is_ok()
    return player


def _register_solo(world: World, *, by_admin: bool) -> Entrant | None:
    player = _new_player(world)
    if by_admin:
        result = participant_admin_addition.add_user_participant_by_admin(
            world.party_id, world.tournament_id, player, world.env.admin
        )
    else:
        result = registration_service.register_user(
            world.party_id, world.tournament_id, player
        )
    if result.is_err():
        world.note_error('register', result.unwrap_err())
        return None
    return Entrant(
        participant_id=result.unwrap().id,
        manager=player,
        members=[player],
        is_team=False,
    )


def _register_team(world: World, *, complete: bool) -> Entrant | None:
    entry = world.case.switches.entry
    captain = _new_player(world)
    created = team_captain_service.create_team_for_captain(
        world.party_id, world.tournament_id, captain, 'Team ' + generate_token()
    )
    if created.is_err():
        world.note_error('create team', created.unwrap_err())
        return None
    team = created.unwrap()
    member_count = entry.team_size + entry.substitutes if complete else 1
    members = [captain]
    for _ in range(member_count - 1):
        mate = _new_player(world)
        joined = team_invite_service.join_team_by_invite_code(
            world.party_id, world.tournament_id, _invite_code(team.id), mate
        )
        if joined.is_err():
            world.note_error('join team', joined.unwrap_err())
            return None
        members.append(mate)
    if complete:
        ready = team_captain_service.set_managed_team_ready_state(
            world.party_id, world.tournament_id, team.id, captain, ready=True
        )
        if ready.is_err():
            world.note_error('team ready', ready.unwrap_err())
            return None
    return Entrant(
        participant_id=team.id,
        manager=captain,
        members=members,
        is_team=True,
        ready=complete,
    )


def _expect_full(world: World) -> None:
    """One more registration than the limit is refused."""
    player = _new_player(world)
    if world.case.switches.entry.mode == RegistrationMode.team:
        result = team_captain_service.create_team_for_captain(
            world.party_id, world.tournament_id, player, 'one team too many'
        )
    else:
        result = registration_service.register_user(
            world.party_id, world.tournament_id, player
        )
    if result.is_ok():
        world.note_error('Limit', 'registration beyond the limit accepted')
    else:
        world.expected_errors.append('Limit: ' + result.unwrap_err())


SEEDINGS = ('none', 'partial', 'full', 'reverse')


def seed_entrants(world: World) -> None:
    """The admin seeds the ready entrants: in the order of registration
    (`full`), only the first half (`partial`), in reverse order
    (`reverse`), or not at all (`none`)."""
    ready = [entrant for entrant in world.entrants if entrant.ready]
    seeding = world.case.switches.seeding
    if seeding == 'none':
        return
    if seeding == 'partial':
        ready = ready[: len(ready) // 2]
    elif seeding == 'reverse':
        ready = list(reversed(ready))
    for seed, entrant in enumerate(ready, start=1):
        result = seed_service.set_participant_seed(
            world.party_id,
            world.tournament_id,
            entrant.participant_id,
            seed,
            world.env.admin,
        )
        if result.is_err():
            world.note_error('seed', result.unwrap_err())


# --- check-in ---------------------------------------------------------


def check_in(world: World) -> None:
    """Every ready entrant checks in (the first one via the admin); with
    `missed`, the last ready entrant does not."""
    checkin = world.case.switches.checkin
    if checkin == CHECKIN_OFF:
        return
    ready = [
        entrant
        for entrant in world.entrants
        if entrant.ready and entrant.dropout is None
    ]
    if checkin == CHECKIN_SOME_MISSED and ready:
        ready[-1].missed_checkin = True
    for index, entrant in enumerate(ready):
        if entrant.missed_checkin:
            continue
        if index == 0:
            result = checkin_service.set_checkin_by_admin(
                world.party_id,
                world.tournament_id,
                entrant.participant_id,
                True,
                world.env.admin,
            )
        else:
            result = checkin_service.check_in(
                world.party_id, world.tournament_id, entrant.manager
            )
        if result.is_err():
            world.note_error('Check-in', result.unwrap_err())


def end_checkin(world: World) -> None:
    """The admin ends the check-in window now (form field "check-in
    ends")."""
    if world.case.switches.checkin == CHECKIN_OFF:
        return
    db_tournament = db.session.get(DbTournament, world.tournament_id)
    db_tournament.checkin_close_at = datetime.utcnow() - timedelta(seconds=1)
    db.session.commit()


def pass_deadlines(world: World) -> None:
    """Time passes the registration deadline and the roster lock once
    everybody is registered and seeded (case switch
    `deadlines_passed`): both stay in the stored state for everything
    after, the separation proof B1 needs them varied there."""
    if not world.case.switches.deadlines_passed:
        return
    db_tournament = db.session.get(DbTournament, world.tournament_id)
    now = datetime.utcnow()
    lock_gap = (
        db_tournament.roster_lock_at - db_tournament.registration_deadline
    )
    db_tournament.roster_lock_at = now - timedelta(seconds=1)
    db_tournament.registration_deadline = (
        db_tournament.roster_lock_at - lock_gap
    )
    db.session.commit()


def go_live(world: World) -> bool:
    with _started_before_the_start_rule(world):
        result = tournament_lifecycle_service.publish_tournament(
            world.party_id, world.tournament_id, world.env.admin
        )
    world.statuses_seen.append('live' if result.is_ok() else 'draft')
    if result.is_err():
        world.note_error('go live', result.unwrap_err())
        return False
    world.tournament = result.unwrap()
    return True


def _started_before_the_start_rule(world: World):
    """A lone group stage cannot be started any more; tournaments that
    were started with one before the rule stay playable. Their start is
    made as it was then (the refusal itself is a cell of the state
    tables)."""
    if can_start_by_rule(world.case.core):
        return nullcontext()
    return patch(
        'byceps.services.tournament.domain_service.'
        'find_group_stage_without_follow_up',
        return_value=None,
    )
