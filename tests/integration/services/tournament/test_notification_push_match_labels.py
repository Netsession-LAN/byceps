"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    match_generation,
    match_queries,
    registration_service,
    stage_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.notifications.browser_push_outbox_match_label import (
    build_browser_push_match_label,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token


@pytest.mark.parametrize('grand_final', ['single', 'double'])
@pytest.mark.parametrize('player_count', [4, 5, 8])
def test_double_elimination_push_labels_name_the_bracket(
    admin_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    grand_final,
    player_count,
):
    """Push and Discord DM labels of double elimination matches used to
    fall back to the plain match number, because the stage type was
    compared with enum members instead of their values."""
    tournament = _create_live_tournament(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        grand_final,
        player_count,
    )

    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    labels = [
        build_browser_push_match_label({'match_id': str(match.id)})
        for match in matches
    ]

    assert labels
    assert all(
        label.startswith(('WB', 'LB', 'Grand Final', 'Double Grand Final'))
        for label in labels
    ), labels
    assert any(label.startswith('LB') for label in labels)


def _create_live_tournament(
    party,
    admin_user,
    make_user,
    make_ticket_category,
    grand_final,
    player_count,
):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-de-labels-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS DE Labels',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    stage = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.double_elimination,
            name='Main',
            settings={'grand_final': grand_final},
        ),
        admin_user,
    ).unwrap()
    for _ in range(player_count):
        player = make_user('NS_DeLabels_' + generate_token())
        category = make_ticket_category(
            party.id, 'NS-Ticket-' + generate_token()
        )
        ticket = ticket_creation_service.create_ticket(category, player)
        assert ticket_user_management_service.appoint_user(
            ticket.id, player, player
        ).is_ok()
        assert registration_service.register_user(
            party.id, tournament.id, player
        ).is_ok()
    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()
    assert match_generation.generate_stage_matches(
        party.id, tournament.id, stage.id, admin_user
    ).is_ok()
    return tournament
