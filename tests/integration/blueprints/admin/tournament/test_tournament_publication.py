"""
Publish a tournament that has not started yet (show it and open its
registration), and withdraw that again.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import tournament_publication
from byceps.services.tournament.dbmodels import DbTournamentAuditLog


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _post(client, url):
    response = client.post(url)
    assert response.status_code == 302
    return response


def _audit_actions(tourney) -> list[str]:
    return list(
        db.session.scalars(
            select(DbTournamentAuditLog.action)
            .filter_by(object_id=tourney.tournament.id)
            .order_by(DbTournamentAuditLog.created_at)
        ).all()
    )


def _flags(tourney) -> tuple[bool, bool]:
    tournament = tourney.reload()
    return tournament.visible_on_site, tournament.registration_open


def test_withdraw_and_open_again(page_make_tourney, page_manager):
    tourney = page_make_tourney(count=2, publish=False, generate=False)
    ids = (tourney.party.id, tourney.tournament.id)

    for _ in range(2):
        tournament_publication.withdraw_publication(*ids, page_manager).unwrap()
        assert _flags(tourney) == (False, False)

    for _ in range(2):
        tournament_publication.open_registration(*ids, page_manager).unwrap()
        assert _flags(tourney) == (True, True)

    assert len(tourney.participants()) == 2
    assert _audit_actions(tourney)[-4:] == [
        'tournament_publication_withdrawn',
        'tournament_publication_withdrawn',
        'tournament_registration_opened',
        'tournament_registration_opened',
    ]


def test_only_before_the_start(page_make_tourney, page_manager):
    tourney = page_make_tourney(count=2, generate=False)
    ids = (tourney.party.id, tourney.tournament.id)

    for change in (
        tournament_publication.withdraw_publication,
        tournament_publication.open_registration,
    ):
        assert change(*ids, page_manager).unwrap_err() == (
            'Die Veröffentlichung lässt sich nur vor dem Turnierstart ändern.'
        )
    assert _flags(tourney) == (True, True)


def test_routes(page_client, page_assert_flash, page_make_tourney):
    tourney = page_make_tourney(count=2, publish=False, generate=False)

    response = _post(page_client, tourney.url + '/withdraw_publication')
    assert response.location.endswith(
        f'/tournaments/{tourney.tournament.id}?tab=overview'
    )
    page_assert_flash(
        page_client,
        'success',
        'Die Veröffentlichung wurde zurückgezogen. '
        'Die Anmeldung ist geschlossen.',
    )
    assert _flags(tourney) == (False, False)

    _post(page_client, tourney.url + '/open_registration')
    page_assert_flash(
        page_client,
        'success',
        'Das Turnier ist veröffentlicht. Die Anmeldung ist offen.',
    )
    assert _flags(tourney) == (True, True)


def test_routes_need_the_manage_permission(
    page_viewer_client, page_make_tourney
):
    tourney = page_make_tourney(count=2, publish=False, generate=False)

    for action in ('withdraw_publication', 'open_registration'):
        response = page_viewer_client.post(f'{tourney.url}/{action}')
        assert response.status_code == 403
    assert _flags(tourney) == (True, True)


def test_routes_of_another_party_are_not_found(
    page_client, page_make_tourney, make_party, brand
):
    tourney = page_make_tourney(count=2, publish=False, generate=False)
    other_party = make_party(brand)
    url = tourney.url.replace(str(tourney.party.id), str(other_party.id))

    for action in ('withdraw_publication', 'open_registration'):
        assert page_client.post(f'{url}/{action}').status_code == 404
    assert _flags(tourney) == (True, True)
