"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

import pytest

from byceps.database import db
from byceps.services.tournament import (
    registration_service,
    team_admin_service,
    team_captain_service,
    team_invite_service,
    team_member_service,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.models import NewTeam

from .service_test_helpers import (
    _create_solo_duel,
    _create_team_duel,
    _give_tickets,
    _invite_code,
    _make_users,
)


NO_LOCK = 'no lock'
BEFORE_LOCK = 'before lock'
AFTER_LOCK = 'after lock'


@dataclass(frozen=True)
class RosterSetup:
    party_id: object
    tournament_id: object
    team_id: object
    admin_user: object
    captain: object
    teammate: object
    outsider: object


def _set_roster_lock(tournament_id, lock_state) -> None:
    offsets = {
        NO_LOCK: None,
        BEFORE_LOCK: timedelta(hours=1),
        AFTER_LOCK: -timedelta(hours=1),
    }
    offset = offsets[lock_state]
    db_tournament = db.session.get(DbTournament, tournament_id)
    db_tournament.roster_lock_at = (
        datetime.utcnow() + offset if offset is not None else None
    )
    db.session.commit()


@pytest.fixture
def roster(party, admin_user, make_user, make_ticket_category):
    """A team tournament with a team of a captain and a teammate, and a
    user with a ticket outside of the team."""
    captain, teammate, outsider = _make_users(make_user, 'NS_Roster_', 3)
    _give_tickets(party.id, [captain, teammate, outsider], make_ticket_category)
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-roster-lock-',
        'NS Roster Lock',
        team_size=3,
        substitute_count=0,
    )
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, 'Team Locked'
    ).unwrap()
    assert team_invite_service.join_team_by_invite_code(
        party.id, tournament.id, _invite_code(team.id), teammate
    ).is_ok()
    return RosterSetup(
        party.id,
        tournament.id,
        team.id,
        admin_user,
        captain,
        teammate,
        outsider,
    )


# Actions players can no longer take once the roster is locked.


def _create_team(s):
    return team_captain_service.create_team_for_captain(
        s.party_id, s.tournament_id, s.outsider, 'Team Late'
    )


def _join_by_invite_code(s):
    return team_invite_service.join_team_by_invite_code(
        s.party_id, s.tournament_id, _invite_code(s.team_id), s.outsider
    )


def _add_player(s):
    return team_member_service.add_team_member_by_captain(
        s.party_id, s.tournament_id, s.team_id, s.outsider, s.captain
    )


def _kick_player(s):
    return team_member_service.remove_team_member_by_captain(
        s.party_id, s.tournament_id, s.team_id, s.teammate.id, s.captain
    )


def _change_captain(s):
    return team_member_service.assign_team_captain_by_captain(
        s.party_id, s.tournament_id, s.team_id, s.teammate.id, s.captain
    )


def _regenerate_invite_code(s):
    return team_invite_service.regenerate_team_invite_code_for_manager(
        s.party_id, s.tournament_id, s.team_id, s.captain
    )


def _leave_team(s):
    return registration_service.deregister_user(
        s.party_id, s.tournament_id, s.teammate
    )


LOCKED_PLAYER_ACTIONS = [
    _create_team,
    _join_by_invite_code,
    _add_player,
    _kick_player,
    _change_captain,
    _regenerate_invite_code,
    _leave_team,
]


@pytest.mark.parametrize('action', LOCKED_PLAYER_ACTIONS)
@pytest.mark.parametrize('lock_state', [NO_LOCK, BEFORE_LOCK])
def test_player_roster_action_is_allowed_before_the_lock(
    admin_app, roster, action, lock_state
):
    _set_roster_lock(roster.tournament_id, lock_state)

    assert action(roster).is_ok()


@pytest.mark.parametrize('action', LOCKED_PLAYER_ACTIONS)
def test_player_roster_action_is_refused_after_the_lock(
    admin_app, roster, action
):
    _set_roster_lock(roster.tournament_id, AFTER_LOCK)

    result = action(roster)

    assert result.is_err()
    assert 'gesperrt' in result.unwrap_err()


# Actions that stay possible once the roster is locked.


def _withdraw_team_as_captain(s):
    return registration_service.deregister_user(
        s.party_id, s.tournament_id, s.captain
    )


def _rename_team(s):
    return team_captain_service.update_managed_team_for_captain(
        s.party_id,
        s.tournament_id,
        s.team_id,
        s.captain,
        team_captain_service.TeamUpdate(name='Team Renamed'),
    )


def _create_team_as_admin(s):
    return team_admin_service.create_team_by_admin(
        s.party_id,
        s.tournament_id,
        NewTeam(name='Team By Admin'),
        s.outsider,
        s.admin_user,
    )


def _add_player_as_admin(s):
    return team_admin_service.add_team_member_by_admin(
        s.party_id, s.tournament_id, s.team_id, s.outsider, s.admin_user
    )


def _remove_player_as_admin(s):
    return team_admin_service.remove_team_member_by_admin(
        s.party_id, s.tournament_id, s.team_id, s.teammate.id, s.admin_user
    )


def _set_captain_as_admin(s):
    return team_admin_service.assign_team_captain_by_admin(
        s.party_id, s.tournament_id, s.team_id, s.teammate.id, s.admin_user
    )


@pytest.mark.parametrize(
    'action',
    [
        _withdraw_team_as_captain,
        _rename_team,
        _create_team_as_admin,
        _add_player_as_admin,
        _remove_player_as_admin,
        _set_captain_as_admin,
    ],
)
def test_action_is_still_allowed_after_the_lock(admin_app, roster, action):
    _set_roster_lock(roster.tournament_id, AFTER_LOCK)

    assert action(roster).is_ok()


def test_solo_registration_ignores_the_roster_lock(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    (player,) = _make_users(make_user, 'NS_RosterSolo_', 1)
    _give_tickets(party.id, [player], make_ticket_category)
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-roster-lock-solo-', 'NS Solo Lock'
    )
    _set_roster_lock(tournament.id, AFTER_LOCK)

    assert registration_service.register_user(
        party.id, tournament.id, player
    ).is_ok()
    assert registration_service.deregister_user(
        party.id, tournament.id, player
    ).is_ok()
