"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    registration_validation,
    team_captain_service,
    team_invite_service,
    team_member_service,
)
from byceps.services.tournament.models import (
    ParticipantStatus,
    StageType,
)

from .service_test_helpers import (
    _assign_party_ticket_to_user,
    _create_stage,
    _create_team_duel,
    _generate_matches,
    _give_tickets,
    _invite_code,
    _participant_status,
    _publish,
    _team_member_user_ids,
)

from tests.helpers import generate_token


def _create_captain_team(party, admin_user, labels, team_size, captain):
    """Create a team tournament without substitutes (`labels` is slug
    prefix, title and team name) and a team for the captain."""
    slug_prefix, title, team_name = labels
    tournament = _create_team_duel(
        party.id,
        admin_user,
        slug_prefix,
        title,
        team_size=team_size,
        substitute_count=0,
    )
    team_result = team_captain_service.create_team_for_captain(
        party.id, tournament.id, captain, team_name
    )
    assert team_result.is_ok()
    return tournament, team_result.unwrap()


def test_team_captain_can_toggle_ready_state(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    teammate = make_user('NS_ReadyMate_' + generate_token())
    _give_tickets(party.id, [user, teammate], make_ticket_category)

    tournament, team = _create_captain_team(
        party,
        admin_user,
        ('tournament-ready-toggle-', 'NS Ready Toggle', 'Team Ready'),
        2,
        user,
    )

    def set_ready(ready):
        return team_captain_service.set_managed_team_ready_state(
            party.id,
            tournament.id,
            team.id,
            user,
            ready=ready,
        )

    not_ready_yet_result = set_ready(True)
    assert not_ready_yet_result.is_err()
    assert 'nicht vollständig' in not_ready_yet_result.unwrap_err().lower()

    invite_code = _invite_code(team.id)
    assert invite_code

    join_result = team_invite_service.join_team_by_invite_code(
        party.id,
        tournament.id,
        invite_code,
        teammate,
    )
    assert join_result.is_ok()

    set_ready_result = set_ready(True)
    assert set_ready_result.is_ok()
    assert set_ready_result.unwrap().status == ParticipantStatus.ready

    set_forming_result = set_ready(False)
    assert set_forming_result.is_ok()
    assert set_forming_result.unwrap().status == ParticipantStatus.forming


def test_captain_can_add_and_remove_team_member(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    teammate = make_user('NS_AddRemove_' + generate_token())
    _give_tickets(party.id, [user, teammate], make_ticket_category)

    tournament, participant = _create_captain_team(
        party,
        admin_user,
        ('tournament-add-remove-', 'NS Team Member Management', 'Team Manage'),
        3,
        user,
    )

    add_result = team_member_service.add_team_member_by_captain(
        party.id,
        tournament.id,
        participant.id,
        teammate,
        user,
    )
    assert add_result.is_ok()

    member_user_ids_after_add = _team_member_user_ids(participant.id)
    assert member_user_ids_after_add == {user.id, teammate.id}

    remove_result = team_member_service.remove_team_member_by_captain(
        party.id,
        tournament.id,
        participant.id,
        teammate.id,
        user,
    )
    assert remove_result.is_ok()

    member_user_ids_after_remove = _team_member_user_ids(participant.id)
    assert member_user_ids_after_remove == {user.id}


def test_captain_can_regenerate_team_invite_code(
    admin_app, party, admin_user, user, make_ticket_category
):
    _assign_party_ticket_to_user(party.id, user, make_ticket_category)

    tournament, participant = _create_captain_team(
        party,
        admin_user,
        ('tournament-regen-invite-', 'NS Invite Regeneration', 'Team Invite'),
        5,
        user,
    )

    invite_code_before = _invite_code(participant.id)
    assert invite_code_before

    regenerate_result = (
        team_invite_service.regenerate_team_invite_code_for_manager(
            party.id,
            tournament.id,
            participant.id,
            user,
        )
    )
    assert regenerate_result.is_ok()
    invite_code_after = regenerate_result.unwrap()
    assert invite_code_after
    assert invite_code_after != invite_code_before

    lookup_result = team_invite_service.get_team_invite_code_for_manager(
        party.id,
        tournament.id,
        participant.id,
        user.id,
    )
    assert lookup_result.is_ok()
    assert lookup_result.unwrap() == invite_code_after


def _create_team_with_substitute(
    party, admin_user, user, make_user, make_ticket_category
):
    """Team tournament (size 2, 1 substitute) with a team of captain and two
    mates; return the tournament, the team and the mates."""
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-subs-',
        'NS Subs',
        team_size=2,
        substitute_count=1,
    )
    _create_stage(
        party.id, tournament.id, admin_user, StageType.single_elimination, 'SE'
    )

    _assign_party_ticket_to_user(party.id, user, make_ticket_category)
    team = team_captain_service.create_team_for_captain(
        party.id, tournament.id, user, 'Team Subs'
    ).unwrap()
    invite_code = _invite_code(team.id)
    mates = []
    for _ in range(2):
        mate = make_user('NS_SubMate_' + generate_token())
        _assign_party_ticket_to_user(party.id, mate, make_ticket_category)
        assert team_invite_service.join_team_by_invite_code(
            party.id, tournament.id, invite_code, mate
        ).is_ok()
        mates.append(mate)
    return tournament, team, mates


def test_team_with_substitutes_can_be_ready(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    tournament, team, mates = _create_team_with_substitute(
        party, admin_user, user, make_user, make_ticket_category
    )

    # team size + substitute
    ready_result = team_captain_service.set_managed_team_ready_state(
        party.id, tournament.id, team.id, user, ready=True
    )
    assert ready_result.is_ok(), ready_result
    assert registration_validation.validate_bracket_ready_team_sizes(
        tournament, [ready_result.unwrap()]
    ).is_ok()

    # down to the team size: still ready
    assert team_member_service.remove_team_member_by_captain(
        party.id, tournament.id, team.id, mates[0].id, user
    ).is_ok()
    assert _participant_status(team.id) == ParticipantStatus.ready.value

    # below the team size: no longer ready
    assert team_member_service.remove_team_member_by_captain(
        party.id, tournament.id, team.id, mates[1].id, user
    ).is_ok()
    assert _participant_status(team.id) == ParticipantStatus.forming.value


def _create_ready_solo_teams(
    party, tournament, make_user, make_ticket_category
):
    """Create two ready one-person teams; return captains and teams."""
    captains, teams = [], []
    for index in range(2):
        captain = make_user('NS_Unready_' + generate_token())
        _assign_party_ticket_to_user(party.id, captain, make_ticket_category)
        team = team_captain_service.create_team_for_captain(
            party.id, tournament.id, captain, f'Unready {index}'
        ).unwrap()
        assert team_captain_service.set_managed_team_ready_state(
            party.id, tournament.id, team.id, captain, ready=True
        ).is_ok()
        captains.append(captain)
        teams.append(team)
    return captains, teams


def test_captain_cannot_unready_a_team_that_is_in_the_bracket(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-unready-',
        'NS Unready',
        team_size=1,
        substitute_count=0,
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'SE',
        {'include_consolation_final': False},
    )
    captains, teams = _create_ready_solo_teams(
        party, tournament, make_user, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    result = team_captain_service.set_managed_team_ready_state(
        party.id, tournament.id, teams[0].id, captains[0], ready=False
    )

    assert result.is_err()
    status = _participant_status(teams[0].id)
    assert status == ParticipantStatus.ready.value
