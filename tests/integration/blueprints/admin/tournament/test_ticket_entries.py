"""
Admin pages of the participants from tickets: a tab and a link in the
tab of the participants and in the section "Registration" of the
settings once a category is assigned (before, only a link to set it up,
in a tournament of single players), the preview,
the reconciliation by hand, and the hints after the draw.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.ticketing import ticket_revocation_service
from byceps.services.tournament import tournament_service
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.models import (
    ParticipantStatus,
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.ticket_entries.source_queries import (
    get_sources,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)
from byceps.database import db

from tests.helpers import generate_token
from tests.integration.services.tournament.service_test_helpers import (
    _create_stage,
    _generate_matches,
)
from tests.integration.services.tournament.ticket_entry_helpers import (
    active_user_ids,
    create_category,
    issue_ticket,
    make_players,
    participant_id_of,
)


ADMIN_BASE_URL = 'http://admin.acmecon.test/tournaments'


@pytest.fixture(scope='module')
def party_url(tourney_party):
    return f'{ADMIN_BASE_URL}/for_party/{tourney_party.id}'


@pytest.fixture
def tournament(tourney_party, tourney_admin):
    return tournament_service.create_tournament(
        tourney_party.id,
        f'tickets-{generate_token().lower()}',
        tourney_admin,
        TournamentFieldValues(
            title='Ticket Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()


def _view(client, party_url, tournament, tab):
    response = client.get(f'{party_url}/tournaments/{tournament.id}?tab={tab}')
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _post(client, party_url, tournament, path, data=None):
    return client.post(
        f'{party_url}/tournaments/{tournament.id}/ticket_entries{path}',
        data=data or {},
    )


SET_UP_LINK = 'Tickets als Anmeldung einrichten'


def test_without_a_category_only_a_link_sets_it_up(
    tourney_admin_client,
    party_url,
    tournament,
    tourney_party,
    make_ticket_category,
):
    create_category(tourney_party, make_ticket_category)

    participants = _view(
        tourney_admin_client, party_url, tournament, 'participants'
    )
    overview = _view(tourney_admin_client, party_url, tournament, 'overview')
    tab = _view(tourney_admin_client, party_url, tournament, 'ticket_entries')

    assert participants.count('tab=ticket_entries') == 1
    assert SET_UP_LINK in participants
    assert 'tab=ticket_entries' not in overview
    assert 'name="ticket_category_id"' in tab


def test_settings_section_registration_links_to_set_it_up(
    tourney_admin_client, tourney_viewer_client, party_url, tournament
):
    settings = _view(tourney_admin_client, party_url, tournament, 'settings')
    viewer_settings = _view(
        tourney_viewer_client, party_url, tournament, 'settings'
    )

    registration = settings[settings.index('id="registration"') :]
    registration = registration[: registration.index('id="checkin"')]
    assert SET_UP_LINK in registration
    assert 'tab=ticket_entries' not in viewer_settings


def test_no_link_to_set_it_up_for_teams(
    tourney_admin_client, party_url, tourney_party, tourney_admin
):
    tournament = tournament_service.create_tournament(
        tourney_party.id,
        f'tickets-{generate_token().lower()}',
        tourney_admin,
        TournamentFieldValues(
            title='Ticket Team Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.team,
            team_size=2,
            substitute_count=0,
        ),
    ).unwrap()

    participants = _view(
        tourney_admin_client, party_url, tournament, 'participants'
    )

    assert 'tab=ticket_entries' not in participants


def test_no_link_to_set_it_up_without_the_permission(
    tourney_viewer_client, party_url, tournament
):
    participants = _view(
        tourney_viewer_client, party_url, tournament, 'participants'
    )

    assert 'tab=ticket_entries' not in participants


def test_a_category_is_assigned_previewed_and_reconciled(
    tourney_admin_client,
    party_url,
    tournament,
    tourney_party,
    make_user,
    make_ticket_category,
):
    category = create_category(tourney_party, make_ticket_category)
    [player] = make_players(make_user, 1)
    ticket = issue_ticket(category, player)

    assigned = _post(
        tourney_admin_client,
        party_url,
        tournament,
        '/sources',
        {'ticket_category_id': str(category.id), 'division_id': ''},
    )
    page = _view(tourney_admin_client, party_url, tournament, 'ticket_entries')
    reconciled = _post(
        tourney_admin_client, party_url, tournament, '/reconcile'
    )
    after = _view(tourney_admin_client, party_url, tournament, 'ticket_entries')
    participants = _view(
        tourney_admin_client, party_url, tournament, 'participants'
    )

    assert assigned.status_code == 302
    assert [s.ticket_category_id for s in get_sources(tournament.id)] == [
        category.id
    ]
    assert category.title in page
    assert player.screen_name in page
    assert ticket.code in page
    assert reconciled.status_code == 302
    assert active_user_ids(tournament) == [player.id]
    assert 'tabs-tab--current' in after
    assert participants.count('tab=ticket_entries') == 2  # tab and hint
    settings = _view(tourney_admin_client, party_url, tournament, 'settings')
    assert settings.count('tab=ticket_entries') == 2  # tab and section


def test_a_category_is_removed(
    tourney_admin_client,
    party_url,
    tournament,
    tourney_party,
    tourney_admin,
    make_ticket_category,
):
    category = create_category(tourney_party, make_ticket_category)
    _post(
        tourney_admin_client,
        party_url,
        tournament,
        '/sources',
        {'ticket_category_id': str(category.id)},
    )
    [source] = get_sources(tournament.id)

    response = _post(
        tourney_admin_client,
        party_url,
        tournament,
        f'/sources/{source.id}/delete',
    )

    assert response.status_code == 302
    assert get_sources(tournament.id) == []


def test_a_drawn_participant_without_ticket_is_withdrawn_by_hand(
    tourney_admin_client,
    party_url,
    tournament,
    tourney_party,
    tourney_admin,
    make_user,
    make_ticket_category,
):
    category = create_category(tourney_party, make_ticket_category)
    players = make_players(make_user, 2)
    tickets = [issue_ticket(category, player) for player in players]
    _post(
        tourney_admin_client,
        party_url,
        tournament,
        '/sources',
        {'ticket_category_id': str(category.id)},
    )
    _post(tourney_admin_client, party_url, tournament, '/reconcile')
    stage = _create_stage(
        tourney_party.id,
        tournament.id,
        tourney_admin,
        StageType.single_elimination,
        'Main',
        {'include_consolation_final': False},
    )
    _generate_matches(tourney_party.id, tournament.id, stage.id, tourney_admin)
    ticket_revocation_service.revoke_ticket(tickets[0].id, tourney_admin)
    participant_id = participant_id_of(tournament, players[0].id)
    other_id = participant_id_of(tournament, players[1].id)

    page = _view(tourney_admin_client, party_url, tournament, 'ticket_entries')
    overview = _view(tourney_admin_client, party_url, tournament, 'overview')
    refused = _post(
        tourney_admin_client,
        party_url,
        tournament,
        f'/participants/{other_id}/withdraw',
    )
    withdrawn = _post(
        tourney_admin_client,
        party_url,
        tournament,
        f'/participants/{participant_id}/withdraw',
    )

    assert f'/participants/{participant_id}/withdraw' in page
    assert 'tab=ticket_entries' in overview
    assert refused.status_code == 404
    assert withdrawn.status_code == 302
    db.session.expire_all()
    status = db.session.get(DbTournamentParticipant, participant_id).status
    assert status == ParticipantStatus.dropped.value
