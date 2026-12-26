"""
Changes of the field and of a roster at the same time – by an admin, a
captain or the player on the site – end as one of the two orders: a
player ends up in one team at most, a member is removed once and
a team has one captain, the admins of a tournament are saved
one after the other. Leaving twice at the same time is covered by
`test_deregistration_races`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass

import pytest
from sqlalchemy import func, select, update

from byceps.database import db
from byceps.services.tournament import (
    participant_admin_addition,
    registration_service,
    team_admin_service,
    team_captain_service,
    team_invite_service,
    team_member_service,
    tournament_admin_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAuditLog,
    DbTournamentParticipant,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import NewTeam, TeamMemberRole
from byceps.services.tournament.tournament_queries import (
    ACTIVE_PARTICIPANT_STATUS_VALUES,
)

from .race_helpers import count_ok, errors, run_at_once, run_between
from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_solo_duel,
    _create_team_duel,
    _invite_code,
)

from tests.helpers import generate_token


@dataclass(frozen=True, kw_only=True)
class Field:
    party_id: str
    tournament_id: object
    team_a: object
    team_b: object
    captain_a: object
    captain_b: object
    admin: object


@pytest.fixture
def make_ticketed_user(party, make_user, make_ticket_category):
    def _make():
        user = make_user('NS_Roster_' + generate_token())
        _assign_party_ticket_to_user(party.id, user, make_ticket_category)
        return user

    return _make


def _open_for_registration(tournament_id) -> None:
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament_id)
        .values(registration_open=True)
    )
    db.session.commit()


@pytest.fixture
def field(admin_app, party, admin_user, make_ticketed_user):
    """A team tournament (size 3) in draft, open for registration, with
    the teams A and B of their captains."""
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-roster-race-',
        'NS Roster Race',
        team_size=3,
        substitute_count=0,
    )
    _open_for_registration(tournament.id)
    captains = [make_ticketed_user(), make_ticketed_user()]
    team_a, team_b = [
        team_captain_service.create_team_for_captain(
            party.id, tournament.id, captain, f'Team {name}'
        ).unwrap()
        for captain, name in zip(captains, 'AB', strict=True)
    ]
    return Field(
        party_id=party.id,
        tournament_id=tournament.id,
        team_a=team_a,
        team_b=team_b,
        captain_a=captains[0],
        captain_b=captains[1],
        admin=admin_user,
    )


def _team(field, name):
    return field.team_a if name == 'A' else field.team_b


def _captain(field, name):
    return field.captain_a if name == 'A' else field.captain_b


# Ways a player enters the field; `name` is the team that is joined.


def _admin_create(field, player, name):
    return lambda: team_admin_service.create_team_by_admin(
        field.party_id,
        field.tournament_id,
        NewTeam(name=f'Admin Team {name} ' + generate_token()),
        player,
        field.admin,
    )


def _site_create(field, player, name):
    return lambda: team_captain_service.create_team_for_captain(
        field.party_id, field.tournament_id, player, f'Own Team {name}'
    )


def _admin_member_add(field, player, name):
    return lambda: team_admin_service.add_team_member_by_admin(
        field.party_id,
        field.tournament_id,
        _team(field, name).id,
        player,
        field.admin,
    )


def _captain_member_add(field, player, name):
    return lambda: team_member_service.add_team_member_by_captain(
        field.party_id,
        field.tournament_id,
        _team(field, name).id,
        player,
        _captain(field, name),
    )


def _site_join(field, player, name):
    invite_code = _invite_code(_team(field, name).id)
    return lambda: team_invite_service.join_team_by_invite_code(
        field.party_id, field.tournament_id, invite_code, player
    )


ENTRIES = {
    'admin_create': _admin_create,
    'site_create': _site_create,
    'admin_member_add': _admin_member_add,
    'captain_member_add': _captain_member_add,
    'site_join': _site_join,
}


def _active_team_count(field, user) -> int:
    return db.session.scalar(
        select(func.count(DbTournamentTeamMember.id))
        .join(
            DbTournamentParticipant,
            DbTournamentTeamMember.participant_id == DbTournamentParticipant.id,
        )
        .filter(DbTournamentTeamMember.user_id == user.id)
        .filter(DbTournamentParticipant.tournament_id == field.tournament_id)
        .filter(
            DbTournamentParticipant.status.in_(ACTIVE_PARTICIPANT_STATUS_VALUES)
        )
    )


@pytest.mark.parametrize('second', list(ENTRIES))
@pytest.mark.parametrize(
    'first', ['admin_create', 'admin_member_add', 'captain_member_add']
)
def test_a_player_enters_twice_at_once(
    admin_app, field, make_ticketed_user, first, second
):
    """The second entry of the same player is refused – the player
    is in one team only, never captain of two or member of two."""
    player = make_ticketed_user()

    # The second entry lands between the checks and the writes of the
    # first one (which, without the lock, has checked the player).
    outcomes = run_between(
        admin_app,
        ENTRIES[first](field, player, 'A'),
        ENTRIES[second](field, player, 'B'),
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert outcomes[0].ok
    assert _active_team_count(field, player) == 1


# Changes of a roster.


def _admin_remove(field, member):
    return lambda: team_admin_service.remove_team_member_by_admin(
        field.party_id,
        field.tournament_id,
        field.team_a.id,
        member.id,
        field.admin,
    )


def _captain_remove(field, member):
    return lambda: team_member_service.remove_team_member_by_captain(
        field.party_id,
        field.tournament_id,
        field.team_a.id,
        member.id,
        field.captain_a,
    )


def _admin_captain_set(field, member):
    return lambda: team_admin_service.assign_team_captain_by_admin(
        field.party_id,
        field.tournament_id,
        field.team_a.id,
        member.id,
        field.admin,
    )


def _captain_assign(field, member):
    return lambda: team_member_service.assign_team_captain_by_captain(
        field.party_id,
        field.tournament_id,
        field.team_a.id,
        member.id,
        field.captain_a,
    )


ROSTER_CHANGES = {
    'admin_remove': _admin_remove,
    'captain_remove': _captain_remove,
    'admin_captain_set': _admin_captain_set,
    'captain_assign': _captain_assign,
}


def _with_two_members(field, make_ticketed_user):
    members = [make_ticketed_user(), make_ticketed_user()]
    for member in members:
        assert _admin_member_add(field, member, 'A')().is_ok()
    return members


def _captains_of_team_a(field) -> set:
    return set(
        db.session.scalars(
            select(DbTournamentTeamMember.user_id).filter_by(
                participant_id=field.team_a.id,
                role=TeamMemberRole.captain.value,
            )
        )
    )


def _audit_count(object_id, action) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentAuditLog)
        .filter_by(object_id=object_id, action=action)
    )


@pytest.mark.parametrize('second', ['admin_remove', 'captain_remove'])
@pytest.mark.parametrize('first', ['admin_remove', 'captain_remove'])
def test_a_member_removed_twice_at_once(
    admin_app, field, make_ticketed_user, first, second
):
    """The second removal is refused."""
    member, _ = _with_two_members(field, make_ticketed_user)

    outcomes = run_between(
        admin_app,
        ROSTER_CHANGES[first](field, member),
        ROSTER_CHANGES[second](field, member),
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _active_team_count(field, member) == 0


# After a handover to the first member, the old captain may no longer
# manage the team; an admin may hand over again.
_OK_AFTER_HANDOVER = {
    'admin_remove': 1,
    'captain_remove': 1,
    'admin_captain_set': 2,
    'captain_assign': 1,
}


@pytest.mark.parametrize('second', list(ROSTER_CHANGES))
@pytest.mark.parametrize('first', ['admin_captain_set', 'captain_assign'])
def test_the_captaincy_handed_over_while_the_roster_changes(
    admin_app, field, make_ticketed_user, first, second
):
    """The team keeps one captain, who manages it."""
    member, other_member = _with_two_members(field, make_ticketed_user)
    target = other_member if second.endswith(('_set', '_assign')) else member

    outcomes = run_between(
        admin_app,
        ROSTER_CHANGES[first](field, member),
        ROSTER_CHANGES[second](field, target),
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == _OK_AFTER_HANDOVER[second]
    manager_user_id = db.session.scalar(
        select(DbTournamentParticipant.manager_user_id).filter_by(
            id=field.team_a.id
        )
    )
    assert _captains_of_team_a(field) == {manager_user_id}


def test_the_admins_saved_twice_at_once(admin_app, field, make_ticketed_user):
    admin_user_ids = {make_ticketed_user().id for _ in range(2)}

    def save():
        return tournament_admin_service.set_tournament_admin_user_ids(
            field.party_id, field.tournament_id, admin_user_ids, field.admin
        )

    outcomes = run_at_once(admin_app, [save, save])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert (
        tournament_admin_service.get_tournament_admin_user_ids(
            field.tournament_id
        )
        == admin_user_ids
    )
    assert _audit_count(field.tournament_id, 'tournament_admins_set') == 2


@pytest.mark.parametrize('second', ['admin_add', 'site_register'])
def test_a_solo_player_added_by_an_admin_twice_at_once(
    admin_app, party, admin_user, make_ticketed_user, second
):
    """The admin addition takes the lock of the registration."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-roster-race-', 'NS Roster Race'
    )
    _open_for_registration(tournament.id)
    player = make_ticketed_user()
    entries = {
        'admin_add': lambda: (
            participant_admin_addition.add_user_participant_by_admin(
                party.id, tournament.id, player, admin_user
            )
        ),
        'site_register': lambda: registration_service.register_user(
            party.id, tournament.id, player
        ),
    }

    outcomes = run_between(admin_app, entries['admin_add'], entries[second])

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert outcomes[0].ok
