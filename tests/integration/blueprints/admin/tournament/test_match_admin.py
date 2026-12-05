"""
Admin match handling of duels: results, walkover, result deletion,
rescheduling, disputes, slots and host.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from uuid import uuid4

import pytest

from byceps.database import db
from byceps.services.tournament import double_grand_final
from byceps.services.tournament.models import MatchState


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _post(client, url, data=None):
    response = client.post(url, data=data or {})
    assert response.status_code == 302
    return response


def _result(match):
    db.session.expire_all()
    return double_grand_final.get_match_results({match.id}).get(match.id)


@pytest.fixture(scope='module')
def live(page_make_tourney):
    """Four players, two open first-round matches, final pending."""
    return page_make_tourney(count=4)


def test_report_result_and_return_to_match(
    page_client, page_assert_flash, live
):
    match = live.open_matches()[0]
    match_url = live.url + f'/matches/{match.id}'

    response = _post(
        page_client,
        match_url + '/result',
        {
            'slot_1_points': '2',
            'slot_2_points': '5',
            'comment': '  ',
            'return_to': 'match',
            'parent_return_to': 'stages',
            'parent_stage_id': str(live.stage.id),
        },
    )

    assert response.location.endswith(
        f'{match_url}?return_to=stages&stage_id={live.stage.id}'.removeprefix(
            'http://admin.acmecon.test'
        )
    )
    page_assert_flash(page_client, 'success', 'Ergebnis wurde gespeichert.')
    assert live.match(match.id).state == MatchState.completed
    result = _result(match)
    assert result.winner_slot == 2
    assert result.score == {'display': '2:5'}

    # A correction needs a comment.
    _post(
        page_client,
        match_url + '/result',
        {'slot_1_points': '5', 'slot_2_points': '2'},
    )
    page_assert_flash(
        page_client,
        'danger',
        'Korrekturen durch Admins brauchen einen Kommentar.',
    )
    assert _result(match).winner_slot == 2


@pytest.mark.parametrize(
    ('data', 'message'),
    [
        (
            {'slot_1_points': '3', 'slot_2_points': '3'},
            (
                'Gleichstände sind bei der manuellen Ergebniserfassung nicht '
                'erlaubt.'
            ),
        ),
        ({'slot_1_points': '3'}, 'Ungültige Ergebnisdaten.'),
        (
            {'slot_1_points': '3', 'slot_2_points': '1000'},
            'Ungültige Ergebnisdaten.',
        ),
    ],
)
def test_invalid_result_is_rejected(
    page_client, page_assert_flash, live, data, message
):
    match = live.matches()[-1]

    response = _post(
        page_client,
        live.url + f'/matches/{match.id}/result',
        {**data, 'return_to': 'match', 'parent_return_to': 'matches'},
    )

    assert response.location.endswith(f'/matches/{match.id}?return_to=matches')
    page_assert_flash(page_client, 'danger', message)
    assert _result(match) is None


def test_result_for_unknown_or_unready_match(page_client, page_flashes, live):
    response = _post(
        page_client,
        live.url + f'/matches/{uuid4()}/result',
        {'slot_1_points': '1', 'slot_2_points': '0'},
    )
    assert response.location.endswith('?tab=matches')
    assert page_flashes(page_client) == [('danger', 'Unbekanntes Match.')]

    final = live.matches()[-1]
    assert final.state == MatchState.pending
    _post(
        page_client,
        live.url + f'/matches/{final.id}/result',
        {
            'slot_1_points': '1',
            'slot_2_points': '0',
            'return_to': 'match',
            'parent_return_to': 'stages',
            'parent_stage_id': 'not-a-uuid',
        },
    )
    (flash,) = page_flashes(page_client)
    assert flash[0] == 'danger'
    assert _result(final) is None


def test_walkover(page_client, page_assert_flash, page_make_tourney):
    tourney = page_make_tourney(count=2)
    (match,) = tourney.matches()
    url = tourney.url + f'/matches/{match.id}/walkover'

    _post(page_client, url, {'winner_slot': '1'})
    page_assert_flash(
        page_client, 'danger', 'Ungültige Daten für den kampflosen Sieg.'
    )

    _post(page_client, url, {'winner_slot': '1', 'comment': 'No show'})
    page_assert_flash(
        page_client, 'success', 'Kampfloser Sieg wurde gespeichert.'
    )
    result = _result(match)
    assert result.winner_slot == 1
    assert result.score == {'walkover': True}

    _post(page_client, url, {'winner_slot': '2', 'comment': 'Again'})
    page_assert_flash(
        page_client,
        'danger',
        'Das Match hat schon ein Ergebnis. Zum Ändern das Ergebnis '
        'korrigieren.',
    )


def test_delete_result(page_client, page_assert_flash, page_make_tourney):
    tourney = page_make_tourney(count=2)
    (match,) = tourney.matches()
    url = tourney.url + f'/matches/{match.id}'

    _post(page_client, url + '/result/delete')
    page_assert_flash(
        page_client, 'danger', 'Für dieses Match ist kein Ergebnis gespeichert.'
    )

    _post(
        page_client,
        url + '/result',
        {'slot_1_points': '1', 'slot_2_points': '0'},
    )
    page_assert_flash(page_client, 'success', 'Ergebnis wurde gespeichert.')

    response = _post(
        page_client, url + '/result/delete', {'return_to': 'match'}
    )
    assert response.location.endswith(f'/matches/{match.id}')
    page_assert_flash(page_client, 'success', 'Ergebnis wurde gelöscht.')
    assert _result(match) is None
    assert tourney.match(match.id).state != MatchState.completed


def test_reschedule(page_client, page_assert_flash, page_make_tourney):
    tourney = page_make_tourney(count=2)
    (match,) = tourney.matches()
    url = tourney.url + f'/matches/{match.id}'

    _post(page_client, url + '/reschedule', {'scheduled_at': 'tomorrow'})
    page_assert_flash(page_client, 'danger', 'Ungültige Planungsdaten.')

    _post(
        page_client,
        url + '/reschedule',
        {'scheduled_at': '2026-12-05T20:15', 'comment': 'Server down'},
    )
    page_assert_flash(page_client, 'success', 'Match wurde neu angesetzt.')
    # entered in the user's time zone (Europe/Berlin), stored in UTC
    assert tourney.match(match.id).scheduled_at == datetime(2026, 12, 5, 19, 15)

    _post(
        page_client,
        url + '/walkover',
        {'winner_slot': '2', 'comment': 'No show'},
    )
    page_assert_flash(
        page_client, 'success', 'Kampfloser Sieg wurde gespeichert.'
    )
    _post(
        page_client,
        url + '/reschedule',
        {'scheduled_at': '2026-12-05T21:00', 'comment': 'Too late'},
    )
    page_assert_flash(
        page_client,
        'danger',
        'Abgeschlossene Matches lassen sich nicht neu ansetzen.',
    )


def test_dispute(page_client, page_assert_flash, live):
    match = live.open_matches()[-1]
    url = live.url + f'/matches/{match.id}/dispute'

    _post(page_client, url, {'reason_code': 'score_conflict'})
    page_assert_flash(page_client, 'danger', 'Ungültige Daten zur Klärung.')

    _post(page_client, url, {'reason_code': 'score_conflict', 'comment': 'Lag'})
    page_assert_flash(page_client, 'success', 'Klärung wurde eröffnet.')
    assert live.match(match.id).state == MatchState.disputed

    final = live.matches()[-1]
    _post(
        page_client,
        live.url + f'/matches/{final.id}/dispute',
        {'reason_code': 'score_conflict', 'comment': 'Too early'},
    )
    # The final waits for its participants.
    page_assert_flash(
        page_client,
        'danger',
        'Für dieses Match stehen noch nicht alle Teilnehmer fest.',
    )


def test_set_slots_in_draft(page_client, page_assert_flash, page_make_tourney):
    tourney = page_make_tourney(count=4, publish=False)
    first, second = tourney.matches()[:2]
    first_slot = tourney.slots(first)[0]
    second_slot = tourney.slots(second)[0]
    url = tourney.url + f'/matches/{first.id}/slots/{first_slot.slot_no}'

    _post(page_client, url, {'participant_id': 'nobody'})
    page_assert_flash(page_client, 'danger', 'Ungültiger Teilnehmer.')

    moved = {'participant_id': str(second_slot.participant_id)}
    _post(page_client, url, moved)
    page_assert_flash(
        page_client,
        'danger',
        'Der Teilnehmer ist in dieser Runde bereits zugewiesen.',
    )

    second_url = (
        tourney.url + f'/matches/{second.id}/slots/{second_slot.slot_no}'
    )
    _post(page_client, second_url, {'participant_id': '', 'comment': 'Free'})
    page_assert_flash(
        page_client, 'success', 'Platz im Match wurde aktualisiert.'
    )
    _post(page_client, url, {**moved, 'comment': 'Swap'})
    page_assert_flash(
        page_client, 'success', 'Platz im Match wurde aktualisiert.'
    )
    assert tourney.slots(second)[0].participant_id is None
    assert tourney.slots(first)[0].participant_id == second_slot.participant_id

    _post(page_client, url, {'participant_id': str(uuid4())})
    page_assert_flash(page_client, 'danger', 'Unbekannter Teilnehmer.')

    _post(page_client, tourney.url + f'/matches/{first.id}/slots/9', {})
    page_assert_flash(page_client, 'danger', 'Unbekannter Platz im Match.')


def test_lineup_of_a_foreign_or_unknown_match_is_not_found(
    page_client, page_make_tourney, live
):
    other = page_make_tourney(count=4, publish=False)
    before = other.slots(other.matches()[0])

    for match_id in [other.matches()[0].id, uuid4()]:
        url = live.url + f'/matches/{match_id}/slots'
        response = page_client.post(url, data={'participant_id_1': ''})
        assert response.status_code == 404

    assert other.slots(other.matches()[0]) == before


def test_slots_are_locked_once_live(page_client, page_assert_flash, live):
    match = live.matches()[0]

    _post(page_client, live.url + f'/matches/{match.id}/slots/1', {})

    page_assert_flash(
        page_client, 'danger', 'Matches lassen sich nur im Entwurf zuweisen.'
    )


def test_host_only_for_flatout2(page_client, page_assert_flash, live):
    url = live.url + f'/matches/{live.matches()[0].id}/host'

    _post(page_client, url, {'host_participant_id': 'host'})
    page_assert_flash(page_client, 'danger', 'Ungültiger Host.')

    _post(page_client, url, {'host_participant_id': ''})
    page_assert_flash(
        page_client, 'danger', 'Dieses Match gehört zu keiner FlatOut-2-Phase.'
    )


@pytest.mark.parametrize(
    'action',
    [
        'result',
        'walkover',
        'result/delete',
        'reschedule',
        'dispute',
        'slots/1',
        'host',
    ],
)
def test_unknown_tournament_is_not_found(page_client, live, action):
    url = (
        'http://admin.acmecon.test/tournaments'
        f'/for_party/{live.party.id}/tournaments/{uuid4()}'
        f'/matches/{uuid4()}/{action}'
    )

    assert page_client.post(url, data={}).status_code == 404
