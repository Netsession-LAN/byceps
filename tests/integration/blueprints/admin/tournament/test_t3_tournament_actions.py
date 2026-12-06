"""Admin tournament actions: status changes and deletion."""

from byceps.services.tournament import (
    result_service,
    stage_service,
)
from byceps.services.tournament.models import TournamentStatus

from tests.helpers import generate_token


pytest_plugins = ['tests.integration.blueprints.admin.tournament.conftest_t3']


def _post(client, url, data=None):
    response = client.post(url, data=data or {})
    assert response.status_code == 302
    return response


def test_publish_and_unpublish(t3_client, t3_assert_flash, t3_make_tourney):
    tourney = t3_make_tourney(count=2, publish=False, generate=False)

    response = _post(t3_client, tourney.url + '/publish')
    assert response.location.endswith(
        f'/tournaments/{tourney.tournament.id}?tab=overview'
    )
    t3_assert_flash(t3_client, 'success', 'Turnier wurde veröffentlicht.')
    assert tourney.reload().status == TournamentStatus.live

    _post(t3_client, tourney.url + '/unpublish')
    t3_assert_flash(t3_client, 'success', 'Turnier ist wieder ein Entwurf.')
    assert tourney.reload().status == TournamentStatus.draft

    _post(t3_client, tourney.url + '/unpublish')
    t3_assert_flash(
        t3_client,
        'danger',
        'Nur laufende Turniere können zurück in den Entwurf.',
    )


def test_publish_without_stage_fails(
    t3_client, t3_flashes, t3_make_tourney, t3_manager
):
    tourney = t3_make_tourney(count=2, publish=False, generate=False)
    stage_service.delete_stage(
        tourney.party.id, tourney.tournament.id, tourney.stage.id, t3_manager
    ).unwrap()

    _post(t3_client, tourney.url + '/publish')

    (flash,) = t3_flashes(t3_client)
    assert flash[0] == 'danger'
    assert tourney.reload().status == TournamentStatus.draft


def test_close_needs_all_results(
    t3_client, t3_assert_flash, t3_make_tourney, t3_manager
):
    tourney = t3_make_tourney(count=2)
    (match,) = tourney.matches()

    _post(t3_client, tourney.url + '/close')
    t3_assert_flash(
        t3_client,
        'danger',
        'Es sind noch 1 Matches offen. Bitte erst alle Ergebnisse eintragen '
        '(oder die Matches als Walkover werten).',
    )

    result_service.report_result(
        tourney.party.id,
        tourney.tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=t3_manager.id,
            idempotency_key='t3-close-' + generate_token(),
            winner_slot=1,
            actor_is_admin_or_referee=True,
        ),
    ).unwrap()

    _post(t3_client, tourney.url + '/close')
    t3_assert_flash(t3_client, 'success', 'Turnier wurde abgeschlossen.')
    assert tourney.reload().status == TournamentStatus.closed

    _post(t3_client, tourney.url + '/cancel')
    t3_assert_flash(
        t3_client,
        'danger',
        'Abgeschlossene Turniere können nicht abgesagt werden.',
    )


def test_cancel_and_delete(t3_client, t3_assert_flash, t3_make_tourney):
    tourney = t3_make_tourney(count=2)

    _post(t3_client, tourney.url + '/delete')
    t3_assert_flash(
        t3_client,
        'danger',
        'Nur Entwürfe und abgesagte Turniere können gelöscht werden. '
        'Sage das Turnier zuerst ab.',
    )

    _post(t3_client, tourney.url + '/cancel')
    t3_assert_flash(t3_client, 'success', 'Turnier wurde abgesagt.')
    assert tourney.reload().status == TournamentStatus.canceled

    _post(t3_client, tourney.url + '/cancel')
    t3_assert_flash(t3_client, 'danger', 'Das Turnier ist bereits abgesagt.')

    response = _post(t3_client, tourney.url + '/delete')
    assert response.location.endswith(f'/for_party/{tourney.party.id}')
    t3_assert_flash(t3_client, 'success', 'Turnier wurde gelöscht.')
    assert tourney.reload() is None
    assert t3_client.get(tourney.url).status_code == 404
