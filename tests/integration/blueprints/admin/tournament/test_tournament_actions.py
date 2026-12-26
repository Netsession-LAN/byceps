"""
Admin tournament actions: status changes and deletion.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    result_service,
    stage_service,
)
from byceps.services.tournament.models import TournamentStatus

from tests.helpers import generate_token


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _post(client, url, data=None):
    response = client.post(url, data=data or {})
    assert response.status_code == 302
    return response


def test_publish_and_unpublish(
    page_client, page_assert_flash, page_make_tourney
):
    tourney = page_make_tourney(count=2, publish=False, generate=False)

    response = _post(page_client, tourney.url + '/publish')
    assert response.location.endswith(
        f'/tournaments/{tourney.tournament.id}?tab=overview'
    )
    page_assert_flash(
        page_client,
        'success',
        'Das Turnier ist gestartet. Die Anmeldung ist geschlossen.',
    )
    assert tourney.reload().status == TournamentStatus.live

    _post(page_client, tourney.url + '/unpublish')
    page_assert_flash(page_client, 'success', 'Der Start wurde zurückgenommen.')
    assert tourney.reload().status == TournamentStatus.draft

    _post(page_client, tourney.url + '/unpublish')
    page_assert_flash(
        page_client,
        'danger',
        'Nur bei einem laufenden Turnier lässt sich der Start zurücknehmen.',
    )


def test_publish_without_stage_fails(
    page_client, page_flashes, page_make_tourney, page_manager
):
    tourney = page_make_tourney(count=2, publish=False, generate=False)
    stage_service.delete_stage(
        tourney.party.id, tourney.tournament.id, tourney.stage.id, page_manager
    ).unwrap()

    _post(page_client, tourney.url + '/publish')

    (flash,) = page_flashes(page_client)
    assert flash[0] == 'danger'
    assert tourney.reload().status == TournamentStatus.draft


def test_close_needs_all_results(
    page_client, page_assert_flash, page_make_tourney, page_manager
):
    tourney = page_make_tourney(count=2)
    (match,) = tourney.matches()

    _post(page_client, tourney.url + '/close')
    page_assert_flash(
        page_client,
        'danger',
        'Es sind noch 1 Matches offen. Bitte erst alle Ergebnisse eintragen '
        '(oder die Matches als kampflosen Sieg werten).',
    )

    result_service.report_result(
        tourney.party.id,
        tourney.tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=page_manager.id,
            idempotency_key='close-' + generate_token(),
            winner_slot=1,
            actor_is_admin_or_referee=True,
        ),
    ).unwrap()

    _post(page_client, tourney.url + '/close')
    page_assert_flash(page_client, 'success', 'Turnier wurde abgeschlossen.')
    assert tourney.reload().status == TournamentStatus.closed

    _post(page_client, tourney.url + '/cancel')
    page_assert_flash(
        page_client,
        'danger',
        'Abgeschlossene Turniere können nicht abgesagt werden.',
    )


def test_cancel_and_delete(page_client, page_assert_flash, page_make_tourney):
    tourney = page_make_tourney(count=2)

    _post(page_client, tourney.url + '/delete')
    page_assert_flash(
        page_client,
        'danger',
        'Nur Entwürfe und abgesagte Turniere können gelöscht werden. '
        'Sage das Turnier zuerst ab.',
    )

    _post(page_client, tourney.url + '/cancel')
    page_assert_flash(page_client, 'success', 'Turnier wurde abgesagt.')
    assert tourney.reload().status == TournamentStatus.canceled

    _post(page_client, tourney.url + '/cancel')
    page_assert_flash(
        page_client, 'danger', 'Das Turnier ist bereits abgesagt.'
    )

    response = _post(page_client, tourney.url + '/delete')
    assert response.location.endswith(f'/for_party/{tourney.party.id}')
    page_assert_flash(page_client, 'success', 'Turnier wurde gelöscht.')
    assert tourney.reload() is None
    assert page_client.get(tourney.url).status_code == 404
