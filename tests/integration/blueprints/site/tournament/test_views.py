"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    tournament_category_service,
    tournament_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token, http_client


def test_anonymous_user_can_view_tournaments_and_details(
    site_app, party, admin_user
):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-public-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Public Visibility',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    with http_client(site_app) as client:
        index_response = client.get('http://www.acmecon.test/tournaments/')
        open_matches_response = client.get(
            'http://www.acmecon.test/tournaments/open-matches'
        )
        detail_response = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}'
        )
        bracket_response = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/bracket'
        )
        matches_response = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/matches'
        )
        ranking_response = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/ranking'
        )
        participants_response = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/participants'
        )
        rules_response = client.get(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/rules'
        )

    assert index_response.status_code == 200
    assert open_matches_response.status_code == 200
    assert tournament.title in index_response.text
    assert detail_response.status_code == 200
    assert bracket_response.status_code == 200
    assert matches_response.status_code == 200
    assert ranking_response.status_code == 200
    assert participants_response.status_code == 200
    assert rules_response.status_code == 302  # no rules: back to overview
    assert tournament.title in detail_response.text


def test_substitutes_are_named_in_the_language_of_the_visitor(
    site_app, party, admin_user
):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-substitutes-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='Substitutes Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.team_captain_managed,
            team_size=2,
            substitute_count=1,
        ),
    ).unwrap()
    url = f'http://www.acmecon.test/tournaments/{tournament.slug}'

    with http_client(site_app) as client:
        english = client.get(url, headers={'Accept-Language': 'en'}).text
        german = client.get(url, headers={'Accept-Language': 'de'}).text

    assert '(+ max. 1 substitute)' in english
    assert 'Ersatzspieler' not in english
    assert '(+ max. 1 Ersatzspieler)' in german


def test_tournaments_are_grouped_by_category_on_index(
    site_app, party, admin_user
):
    main_category_result = (
        tournament_category_service.create_tournament_category(
            party.id, 'Hauptturnier'
        )
    )
    assert main_category_result.is_ok()
    main_category = main_category_result.unwrap()

    side_category_result = (
        tournament_category_service.create_tournament_category(
            party.id, 'Nebenturnier'
        )
    )
    assert side_category_result.is_ok()
    side_category = side_category_result.unwrap()

    main_tourney_result = tournament_service.create_tournament(
        party.id,
        'tournament-main-ui-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='Main UI Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
        category_id=main_category.id,
    )
    assert main_tourney_result.is_ok()

    side_tourney_result = tournament_service.create_tournament(
        party.id,
        'tournament-side-ui-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='Side UI Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
        category_id=side_category.id,
    )
    assert side_tourney_result.is_ok()

    with http_client(site_app) as client:
        response = client.get('http://www.acmecon.test/tournaments/')

    assert response.status_code == 200
    assert 'Hauptturnier' in response.text
    assert 'Nebenturnier' in response.text
    assert response.text.index('Hauptturnier') < response.text.index(
        'Nebenturnier'
    )


def test_anonymous_user_cannot_register(site_app, party, admin_user):
    create_result = tournament_service.create_tournament(
        party.id,
        'tournament-anon-register-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Anonymous Register Forbidden',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )
    assert create_result.is_ok()
    tournament = create_result.unwrap()

    with http_client(site_app) as client:
        response = client.post(
            f'http://www.acmecon.test/tournaments/{tournament.slug}/register'
        )

    assert response.status_code in (302, 403)
