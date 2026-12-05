"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    match_queries,
    participant_admin_service,
    registration_validation,
    slot_assignment,
    team_admin_service,
    tournament_queries,
)
from byceps.services.tournament.models import (
    MatchState,
    NewTeam,
    ParticipantStatus,
    StageType,
)

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _create_team_duel,
    _generate_matches,
    _give_tickets,
    _make_users,
    _register_with_tickets,
    _team_member_user_ids,
)

from tests.helpers import generate_token


def test_admin_can_remove_participant(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_Remove_' + generate_token())

    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-remove-', 'NS Remove Demo'
    )

    _register_with_tickets(
        party.id, tournament.id, [user, challenger], make_ticket_category
    )

    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    challenger_participant = next(
        participant
        for participant in participants
        if participant.user_id == challenger.id
    )

    remove_result = participant_admin_service.remove_participant_by_admin(
        party.id,
        tournament.id,
        challenger_participant.id,
        admin_user,
        comment='Removed by admin.',
    )
    assert remove_result.is_ok()
    assert remove_result.unwrap().status == ParticipantStatus.dropped

    visible_participants_after_remove = (
        tournament_queries.get_participants_for_tournament(
            party.id, tournament.id
        )
    )
    assert all(
        participant.id != challenger_participant.id
        for participant in visible_participants_after_remove
    )


def test_admin_can_add_user_participant_for_solo_tournament(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    candidate = make_user('NS_AdminAdd_' + generate_token())
    _give_tickets(party.id, [candidate], make_ticket_category)

    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-admin-add-', 'NS Admin Add User'
    )

    add_result = participant_admin_service.add_user_participant_by_admin(
        party.id,
        tournament.id,
        candidate,
        admin_user,
    )
    assert add_result.is_ok()
    participant = add_result.unwrap()
    assert participant.user_id == candidate.id

    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    assert any(item.user_id == candidate.id for item in participants)


def _create_admin_team(party, admin_user, slug_prefix, title, team):
    """Create a team tournament (size 5) and a team for `team`, which is
    (team name, captain); return the tournament and the team."""
    team_name, captain = team
    tournament = _create_team_duel(
        party.id,
        admin_user,
        slug_prefix,
        title,
        team_size=5,
        substitute_count=0,
    )

    create_team_result = team_admin_service.create_team_by_admin(
        party.id,
        tournament.id,
        NewTeam(name=team_name),
        captain,
        admin_user,
    )
    assert create_team_result.is_ok()
    return tournament, create_team_result.unwrap()


def test_admin_can_create_team_and_manage_team_members(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    captain = make_user('NS_AdminCaptain_' + generate_token())
    member = make_user('NS_AdminMember_' + generate_token())
    _give_tickets(party.id, [captain, member], make_ticket_category)

    tournament, team_participant = _create_admin_team(
        party,
        admin_user,
        'tournament-admin-team-',
        'NS Admin Team Management',
        ('Team Admin', captain),
    )

    add_member_result = team_admin_service.add_team_member_by_admin(
        party.id,
        tournament.id,
        team_participant.id,
        member,
        admin_user,
    )
    assert add_member_result.is_ok()

    member_user_ids_after_add = _team_member_user_ids(team_participant.id)
    assert member_user_ids_after_add == {captain.id, member.id}

    remove_member_result = team_admin_service.remove_team_member_by_admin(
        party.id,
        tournament.id,
        team_participant.id,
        member.id,
        admin_user,
    )
    assert remove_member_result.is_ok()

    member_user_ids_after_remove = _team_member_user_ids(team_participant.id)
    assert member_user_ids_after_remove == {captain.id}


def test_admin_can_reassign_team_captain(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    captain = make_user('NS_AdminCaptainA_' + generate_token())
    new_captain = make_user('NS_AdminCaptainB_' + generate_token())
    _give_tickets(party.id, [captain, new_captain], make_ticket_category)

    tournament, team_participant = _create_admin_team(
        party,
        admin_user,
        'tournament-admin-captain-',
        'NS Admin Captain Reassign',
        ('Team Captain Test', captain),
    )

    add_member_result = team_admin_service.add_team_member_by_admin(
        party.id,
        tournament.id,
        team_participant.id,
        new_captain,
        admin_user,
    )
    assert add_member_result.is_ok()

    assign_result = team_admin_service.assign_team_captain_by_admin(
        party.id,
        tournament.id,
        team_participant.id,
        new_captain.id,
        admin_user,
    )
    assert assign_result.is_ok()

    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    updated_participant = next(
        participant
        for participant in participants
        if participant.id == team_participant.id
    )
    assert updated_participant.manager_user_id == new_captain.id

    members = registration_validation.get_team_members_for_participants(
        {team_participant.id}
    )[team_participant.id]
    roles_by_user_id = {member.user_id: member.role.value for member in members}
    assert roles_by_user_id[captain.id] == 'player'
    assert roles_by_user_id[new_captain.id] == 'captain'


def _create_admin_added_bracket(party, admin_user, users):
    """Single elimination with `users` added by an admin; return the
    tournament and the generated matches."""
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-admin-slots-',
        'NS Admin Slot Assignment',
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )

    for user in users:
        add_result = participant_admin_service.add_user_participant_by_admin(
            party.id, tournament.id, user, admin_user
        )
        assert add_result.is_ok()

    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament, matches


def _set_slot(tournament, admin_user, match_id, participant_id, comment):
    """Set slot 1 of the match as admin."""
    return slot_assignment.set_match_slot_participant_by_admin(
        tournament.party_id,
        tournament.id,
        slot_assignment.MatchSlotAssignment(
            match_id=match_id,
            slot_no=1,
            participant_id=participant_id,
            comment=comment,
        ),
        admin_user,
    )


def test_admin_can_set_match_slot_participant_for_initial_slots_only(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    users = _make_users(make_user, 'NS_Slot_', 4)
    _give_tickets(party.id, users, make_ticket_category)

    tournament, matches = _create_admin_added_bracket(party, admin_user, users)

    first_round_matches = [match for match in matches if match.round_no == 1]
    assert len(first_round_matches) == 2
    match_a = first_round_matches[0]
    match_b = first_round_matches[1]

    slots_by_match_id = match_queries.get_match_slots({match_a.id, match_b.id})
    match_a_slot_1 = next(
        slot for slot in slots_by_match_id[match_a.id] if slot.slot_no == 1
    )
    match_b_slot_1 = next(
        slot for slot in slots_by_match_id[match_b.id] if slot.slot_no == 1
    )
    assert match_b_slot_1.participant_id is not None
    assert match_a_slot_1.participant_id is not None

    clear_result = _set_slot(
        tournament,
        admin_user,
        match_a.id,
        None,
        'Clear slot for manual reseeding.',
    )
    assert clear_result.is_ok()

    updated_match = match_queries.find_match_for_tournament(
        party.id, tournament.id, match_a.id
    )
    assert updated_match is not None
    assert updated_match.state in {MatchState.pending, MatchState.completed}

    duplicate_result = _set_slot(
        tournament,
        admin_user,
        match_a.id,
        match_b_slot_1.participant_id,
        'Try duplicate participant in same round.',
    )
    assert duplicate_result.is_err()

    final_match = next(match for match in matches if match.round_no > 1)
    linked_slot_result = _set_slot(
        tournament,
        admin_user,
        final_match.id,
        match_a_slot_1.participant_id,
        'Try to override feeder slot.',
    )
    assert linked_slot_result.is_err()


def test_admin_cannot_add_user_without_ticket(
    admin_app, party, admin_user, make_user
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-no-ticket-', 'NS No Ticket'
    )
    candidate = make_user('NS_NoTicket_' + generate_token())

    result = participant_admin_service.add_user_participant_by_admin(
        party.id, tournament.id, candidate, admin_user
    )

    assert result.is_err()
    assert 'ticket' in result.unwrap_err().lower()
