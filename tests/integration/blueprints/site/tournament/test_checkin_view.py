"""
Check-in on the tournament page.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    field_membership,
    registration_service,
    stage_service,
    tournament_lifecycle_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token, http_client, log_in_user


def test_player_checks_in_on_the_tournament_page(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament, players = _tournament_with_open_checkin(
        party, admin_user, make_user, make_ticket_category
    )

    player = players[0]
    log_in_user(player.id)
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}'
    with http_client(site_app, user_id=player.id) as client:
        page = client.get(url)
        assert page.status_code == 200
        assert 'einchecken' in page.text

        response = client.post(url + '/checkin')
        assert response.status_code == 302

        page = client.get(url)
        assert 'Eingecheckt' in page.text

    checkin_state = db.session.scalar(
        select(DbTournamentParticipant.checkin_state).filter_by(
            tournament_id=tournament.id, user_id=player.id
        )
    )
    assert checkin_state == 'checked_in'


def test_player_outside_the_field_still_sees_the_checkin(
    site_app, party, admin_user, make_user, make_ticket_category, monkeypatch
):
    tournament, players = _tournament_with_open_checkin(
        party, admin_user, make_user, make_ticket_category
    )
    player = players[0]
    kept_out = db.session.scalar(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament.id, user_id=player.id
        )
    )
    monkeypatch.setattr(
        field_membership,
        '_field_filters',
        [lambda tournament_ids: {kept_out}],
    )

    log_in_user(player.id)
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}'
    with http_client(site_app, user_id=player.id) as client:
        page = client.get(url)

    assert page.status_code == 200
    assert 'einchecken' in page.text
    assert 'nicht für dieses Turnier angemeldet' not in page.text


def _tournament_with_open_checkin(
    party, admin_user, make_user, make_ticket_category
):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-checkin-view-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Checkin View',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='SE', settings={}
        ),
        admin_user,
    ).unwrap()
    players = []
    for _ in range(2):
        player = make_user('NS_CheckinView_' + generate_token())
        category = make_ticket_category(
            party.id, 'NS-Ticket-' + generate_token()
        )
        ticket = ticket_creation_service.create_ticket(category, player)
        ticket_user_management_service.appoint_user(ticket.id, player, player)
        assert registration_service.register_user(
            party.id, tournament.id, player
        ).is_ok()
        players.append(player)
    assert tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin_user
    ).is_ok()
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(
            checkin_open_at=now - timedelta(minutes=5),
            checkin_close_at=now + timedelta(minutes=10),
        )
    )
    db.session.commit()
    return tournament, players
