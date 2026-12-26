"""
Manual check-in of participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    registration_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.models import (
    CheckinState,
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'


@pytest.fixture(scope='module')
def party_url(tourney_party):
    return f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}'


# check-in


@pytest.fixture(scope='module')
def checkin_tournament(tourney_party, tourney_admin):
    now = datetime.utcnow()
    return tournament_service.create_tournament(
        tourney_party.id,
        f'checkin-{generate_token().lower()}',
        tourney_admin,
        TournamentFieldValues(
            title='Checkin Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
            checkin_open_at=now - timedelta(hours=1),
            checkin_close_at=now + timedelta(hours=1),
        ),
    ).unwrap()


@pytest.fixture(scope='module')
def participant(
    tourney_party, checkin_tournament, make_user, make_ticket_category
):
    player = make_user(f'T1Checkin{generate_token(4)}')
    category = make_ticket_category(tourney_party.id, 'Checkin Ticket')
    ticket = ticket_creation_service.create_ticket(category, player)
    ticket_user_management_service.appoint_user(ticket.id, player, player)
    registration_service.register_user(
        tourney_party.id, checkin_tournament.id, player
    ).unwrap()
    (participant,) = tournament_queries.get_participants_for_tournament(
        tourney_party.id, checkin_tournament.id
    )
    return participant


def _checkin_state(party_id, tournament_id):
    (participant,) = tournament_queries.get_participants_for_tournament(
        party_id, tournament_id
    )
    return participant.checkin_state


def test_check_in_and_revoke_participant(
    tourney_admin_client,
    party_url,
    tourney_party,
    checkin_tournament,
    participant,
    pop_flashes,
):
    url = (
        f'{party_url}/tournaments/{checkin_tournament.id}'
        f'/participants/{participant.id}/checkin'
    )

    response = tourney_admin_client.post(url, data={'checked_in': '1'})

    assert response.status_code == 302
    assert response.location.endswith(
        f'/tournaments/{checkin_tournament.id}?tab=participants'
    )
    assert pop_flashes(tourney_admin_client) == [
        f'{participant.name} ist eingecheckt.'
    ]
    state = _checkin_state(tourney_party.id, checkin_tournament.id)
    assert state == CheckinState.checked_in

    tourney_admin_client.post(url, data={'checked_in': '0'})

    assert pop_flashes(tourney_admin_client) == [
        f'Check-in von {participant.name} zurückgenommen.'
    ]
    state = _checkin_state(tourney_party.id, checkin_tournament.id)
    assert state == CheckinState.pending


def test_check_in_of_unknown_participant_is_refused(
    tourney_admin_client, party_url, checkin_tournament, pop_flashes
):
    response = tourney_admin_client.post(
        f'{party_url}/tournaments/{checkin_tournament.id}'
        f'/participants/{uuid4()}/checkin',
        data={'checked_in': '1'},
    )

    assert response.status_code == 302
    assert pop_flashes(tourney_admin_client) == ['Unbekannter Teilnehmer.']


def test_check_in_in_unknown_tournament_returns_404(
    tourney_admin_client, party_url, participant
):
    response = tourney_admin_client.post(
        f'{party_url}/tournaments/{uuid4()}'
        f'/participants/{participant.id}/checkin',
        data={'checked_in': '1'},
    )

    assert response.status_code == 404


def test_check_in_by_viewer_is_forbidden(
    tourney_viewer_client,
    party_url,
    tourney_party,
    checkin_tournament,
    participant,
):
    response = tourney_viewer_client.post(
        f'{party_url}/tournaments/{checkin_tournament.id}'
        f'/participants/{participant.id}/checkin',
        data={'checked_in': '1'},
    )

    assert response.status_code == 403
    state = _checkin_state(tourney_party.id, checkin_tournament.id)
    assert state == CheckinState.pending
