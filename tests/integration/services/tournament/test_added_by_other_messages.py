"""
When an admin or a captain adds a user, a refusal names that user
instead of addressing the one who adds as the player.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    participant_admin_service,
    team_admin_service,
    team_member_service,
)
from byceps.services.tournament.models import NewTeam

from .service_test_helpers import (
    _create_solo_duel,
    _create_team_duel,
    _give_tickets,
)

from tests.helpers import generate_token


def _refusal(result) -> str:
    assert result.is_err()
    return result.unwrap_err()


def test_admin_refusals_name_the_user(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    without_ticket = make_user('NS_NoTicket_' + generate_token())
    registered = make_user('NS_Twice_' + generate_token())
    _give_tickets(party.id, [registered], make_ticket_category)
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-named-', 'NS Named Refusals'
    )
    participant_admin_service.add_user_participant_by_admin(
        party.id, tournament.id, registered, admin_user
    ).unwrap()

    no_ticket = _refusal(
        participant_admin_service.add_user_participant_by_admin(
            party.id, tournament.id, without_ticket, admin_user
        )
    )
    twice = _refusal(
        participant_admin_service.add_user_participant_by_admin(
            party.id, tournament.id, registered, admin_user
        )
    )

    assert without_ticket.screen_name in no_ticket
    assert registered.screen_name in twice


def test_team_refusals_name_the_user(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    captain = make_user('NS_NamedCaptain_' + generate_token())
    without_ticket = make_user('NS_NamedMate_' + generate_token())
    _give_tickets(party.id, [captain], make_ticket_category)
    tournament = _create_team_duel(
        party.id,
        admin_user,
        'tournament-named-team-',
        'NS Named Team Refusals',
        team_size=3,
        substitute_count=0,
    )
    team = team_admin_service.create_team_by_admin(
        party.id, tournament.id, NewTeam(name='Named'), captain, admin_user
    ).unwrap()

    by_admin = _refusal(
        team_admin_service.add_team_member_by_admin(
            party.id, tournament.id, team.id, without_ticket, admin_user
        )
    )
    captain_again = _refusal(
        team_admin_service.add_team_member_by_admin(
            party.id, tournament.id, team.id, captain, admin_user
        )
    )
    by_captain = _refusal(
        team_member_service.add_team_member_by_captain(
            party.id, tournament.id, team.id, without_ticket, captain
        )
    )

    assert without_ticket.screen_name in by_admin
    assert captain.screen_name in captain_again
    assert without_ticket.screen_name in by_captain
