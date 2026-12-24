"""
Participants from tickets with real tickets: issue, pass on, revoke;
the draw; the limits; and a tournament without an assigned category.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask_babel import gettext

from byceps.services.ticketing import (
    ticket_revocation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import field_membership, registration_service
from byceps.services.tournament.models import RegistrationMode, StageType
from byceps.services.tournament.ticket_entries import (
    reconciliation_service,
    source_service,
)
from byceps.services.tournament.ticket_entries.reconciliation_models import (
    LossReason,
    TicketState,
)

from .division_helpers import (
    create_division,
    create_division_with_stage,
    members_of,
)
from .service_test_helpers import (
    _create_stage,
    _create_team_duel,
    _generate_matches,
    _give_tickets,
)
from .ticket_entry_helpers import (
    active_user_ids,
    assign_category,
    create_category,
    create_tournament,
    entered_ticket_ids,
    issue_ticket,
    issue_unused_ticket,
    make_players,
    participant_id_of,
    reconcile,
)


NO_THIRD_PLACE = {'include_consolation_final': False}


def _states(reconciliation) -> dict:
    return {s.ticket_id: s.state for s in reconciliation.ticket_statuses}


def test_without_an_assigned_category_nothing_changes(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    [player] = make_players(make_user, 1)
    issue_ticket(category, player)

    reconciliation_service.reconcile_tournaments()
    registered = registration_service.register_user(
        party.id, tournament.id, player
    )

    assert registered.is_ok()
    assert active_user_ids(tournament) == [player.id]
    assert entered_ticket_ids(tournament) == []


def test_ticket_holders_are_entered_once(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    players = make_players(make_user, 3)
    tickets = [issue_ticket(category, player) for player in players]
    assign_category(party, tournament, category, admin_user)

    first = reconcile(party, tournament, admin_user)
    second = reconcile(party, tournament, admin_user)

    assert first.change_count == 3
    assert second.change_count == 0
    assert active_user_ids(tournament) == sorted(
        (p.id for p in players), key=str
    )
    assert entered_ticket_ids(tournament) == sorted(
        (t.id for t in tickets), key=str
    )
    assert set(_states(second).values()) == {TicketState.entered}


def test_the_timer_reconciles_too(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    [player] = make_players(make_user, 1)
    issue_ticket(category, player)
    assign_category(party, tournament, category, admin_user)

    assert reconciliation_service.reconcile_tournaments() >= 1
    assert active_user_ids(tournament) == [player.id]


def test_players_do_not_register_themselves(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    entered, other = make_players(make_user, 2)
    issue_ticket(category, entered)
    _give_tickets(party.id, [other], make_ticket_category)
    assign_category(party, tournament, category, admin_user)
    reconcile(party, tournament, admin_user)

    registered = registration_service.register_user(
        party.id, tournament.id, other
    )
    deregistered = registration_service.deregister_user(
        party.id, tournament.id, entered
    )

    message = gettext('Your ticket is your registration.')
    assert registered.unwrap_err() == message
    assert deregistered.unwrap_err() == message
    assert active_user_ids(tournament) == [entered.id]


def test_a_ticket_passed_on_enters_its_new_user(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    old_user, new_user = make_players(make_user, 2)
    ticket = issue_ticket(category, old_user)
    assign_category(party, tournament, category, admin_user)
    reconcile(party, tournament, admin_user)
    old_participant_id = participant_id_of(tournament, old_user.id)

    assert ticket_user_management_service.appoint_user(
        ticket.id, new_user, admin_user
    ).is_ok()
    reconciliation = reconcile(party, tournament, admin_user)

    assert [w.participant_id for w in reconciliation.withdrawals] == [
        old_participant_id
    ]
    assert active_user_ids(tournament) == [new_user.id]
    assert entered_ticket_ids(tournament) == [ticket.id]


def test_a_ticket_without_user_enters_nobody(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    [player] = make_players(make_user, 1)
    ticket = issue_ticket(category, player)
    assign_category(party, tournament, category, admin_user)
    reconcile(party, tournament, admin_user)

    assert ticket_user_management_service.withdraw_user(
        ticket.id, admin_user
    ).is_ok()
    unused = issue_unused_ticket(category, player)
    reconciliation = reconcile(party, tournament, admin_user)

    assert active_user_ids(tournament) == []
    assert _states(reconciliation)[unused.id] == TicketState.without_user


def test_a_revoked_ticket_withdraws_its_user(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    kept, revoked = make_players(make_user, 2)
    issue_ticket(category, kept)
    ticket = issue_ticket(category, revoked)
    assign_category(party, tournament, category, admin_user)
    reconcile(party, tournament, admin_user)

    ticket_revocation_service.revoke_ticket(ticket.id, admin_user)
    reconciliation = reconcile(party, tournament, admin_user)

    assert [w.reason for w in reconciliation.withdrawals] == [
        LossReason.ticket_revoked
    ]
    assert active_user_ids(tournament) == [kept.id]


def test_the_older_ticket_of_a_user_counts(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    day_1 = create_category(party, make_ticket_category)
    day_2 = create_category(party, make_ticket_category)
    [player] = make_players(make_user, 1)
    older = issue_ticket(day_1, player)
    newer = issue_ticket(day_2, player)
    assign_category(party, tournament, day_1, admin_user)
    assign_category(party, tournament, day_2, admin_user)

    reconciliation = reconcile(party, tournament, admin_user)

    assert entered_ticket_ids(tournament) == [older.id]
    assert _states(reconciliation)[newer.id] == TicketState.second_ticket

    ticket_revocation_service.revoke_ticket(older.id, admin_user)
    moved = reconcile(party, tournament, admin_user)

    assert [t.ticket_id for t in moved.transfers] == [newer.id]
    assert active_user_ids(tournament) == [player.id]


def test_a_category_of_a_division_enters_into_it(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division = create_division(
        party, tournament, admin_user, 'Day 1', participant_limit=2
    )
    category = create_category(party, make_ticket_category)
    players = make_players(make_user, 3)
    tickets = [issue_ticket(category, player) for player in players]
    assign_category(party, tournament, category, admin_user, division)

    reconciliation = reconcile(party, tournament, admin_user)

    entered = {participant_id_of(tournament, p.id) for p in players[:2]}
    assert members_of(division.id) == entered
    assert _states(reconciliation)[tickets[2].id] == TicketState.field_full


def test_the_participant_limit_takes_the_oldest_tickets(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user, participant_limit=2)
    category = create_category(party, make_ticket_category)
    players = make_players(make_user, 3)
    for player in players:
        issue_ticket(category, player)
    assign_category(party, tournament, category, admin_user)

    reconcile(party, tournament, admin_user)

    assert active_user_ids(tournament) == sorted(
        (p.id for p in players[:2]), key=str
    )


def test_after_the_draw_only_a_hint_is_given(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    division, stage = create_division_with_stage(
        party, tournament, admin_user, 'Day 1'
    )
    category = create_category(party, make_ticket_category)
    players = make_players(make_user, 4)
    tickets = [issue_ticket(category, player) for player in players]
    assign_category(party, tournament, category, admin_user, division)
    reconcile(party, tournament, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    [late] = make_players(make_user, 1)
    late_ticket = issue_ticket(category, late)

    ticket_revocation_service.revoke_ticket(tickets[0].id, admin_user)
    reconciliation = reconcile(party, tournament, admin_user)

    assert reconciliation.change_count == 0
    assert [(h.participant_id, h.reason) for h in reconciliation.hints] == [
        (
            participant_id_of(tournament, players[0].id),
            LossReason.ticket_revoked,
        )
    ]
    assert _states(reconciliation)[late_ticket.id] == TicketState.field_drawn
    assert len(active_user_ids(tournament)) == 4


def test_a_live_tournament_takes_tickets_until_its_draw(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        NO_THIRD_PLACE,
    )
    category = create_category(party, make_ticket_category)
    players = make_players(make_user, 3)
    for player in players[:2]:
        issue_ticket(category, player)
    assign_category(party, tournament, category, admin_user)
    reconcile(party, tournament, admin_user)
    _publish_live(party, tournament, admin_user)

    issue_ticket(category, players[2])
    reconcile(party, tournament, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    [late] = make_players(make_user, 1)
    issue_ticket(category, late)
    after_draw = reconcile(party, tournament, admin_user)

    assert len(active_user_ids(tournament)) == 3
    assert after_draw.change_count == 0


def _publish_live(party, tournament, admin_user):
    from byceps.services.tournament import tournament_lifecycle_service

    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()


def test_removing_a_category_withdraws_its_users(
    party, admin_user, make_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    [player] = make_players(make_user, 1)
    issue_ticket(category, player)
    source = assign_category(party, tournament, category, admin_user)
    reconcile(party, tournament, admin_user)

    assert source_service.delete_source(
        party.id, tournament.id, source.id, admin_user
    ).is_ok()
    other = assign_category(
        party,
        tournament,
        create_category(party, make_ticket_category),
        admin_user,
    )
    reconcile(party, tournament, admin_user)

    assert other is not None
    assert active_user_ids(tournament) == []


def test_a_category_is_the_registration_for_one_tournament_only(
    party, admin_user, make_ticket_category
):
    first = create_tournament(party, admin_user)
    second = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    assign_category(party, first, category, admin_user)

    result = source_service.create_source(
        party.id, second.id, category.id, None, admin_user
    )

    assert result.unwrap_err() == gettext(
        'This ticket category is already the registration for a tournament.'
    )


def test_team_tournaments_do_not_take_tickets(
    party, admin_user, make_ticket_category
):
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-tickets-',
        'NS Team Tickets',
        team_size=2,
        substitute_count=0,
    )
    category = create_category(party, make_ticket_category)

    result = source_service.create_source(
        party.id, tournament.id, category.id, None, admin_user
    )

    assert tournament.registration_mode == RegistrationMode.team
    assert result.unwrap_err() == gettext(
        'Participants from tickets require solo registration.'
    )


def test_a_division_of_another_tournament_is_refused(
    party, admin_user, make_ticket_category
):
    tournament = create_tournament(party, admin_user)
    other = create_tournament(party, admin_user)
    division = create_division(party, other, admin_user, 'Day 1')
    category = create_category(party, make_ticket_category)

    result = source_service.create_source(
        party.id, tournament.id, category.id, division.id, admin_user
    )

    assert result.unwrap_err() == gettext('Unknown division.')


def test_tickets_manage_the_field(party, admin_user, make_ticket_category):
    tournament = create_tournament(party, admin_user)
    assert not field_membership.is_field_managed_by_extension(tournament.id)

    assign_category(
        party,
        tournament,
        create_category(party, make_ticket_category),
        admin_user,
    )

    assert field_membership.is_field_managed_by_extension(tournament.id)
