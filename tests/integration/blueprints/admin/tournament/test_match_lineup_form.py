"""
The lineup of a match in a draft: all slots in one form, each changed
slot set on its own.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace
from uuid import uuid4

from byceps.services.tournament.blueprints.admin.routes_match_slots import (
    read_slot_changes,
)
from byceps.services.tournament.models import StageType, TournamentMode


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _slot(slot_no, participant_id=None, source=None):
    return SimpleNamespace(
        slot_no=slot_no,
        participant_id=participant_id,
        source_match_slot_id=source,
    )


def test_read_slot_changes_takes_only_changed_manual_slots():
    a, b = uuid4(), uuid4()
    slots = [_slot(1, a), _slot(2, b), _slot(3, None, source=uuid4()), _slot(4)]
    form = {
        'participant_id_1': str(a),
        'participant_id_2': '',
        'participant_id_3': str(a),
    }

    assert read_slot_changes(slots, form) == [(2, None)]


def test_read_slot_changes_refuses_an_invalid_value():
    assert read_slot_changes([_slot(1)], {'participant_id_1': 'x'}) is None


def _post(client, tourney, match, data):
    response = client.post(
        tourney.url + f'/matches/{match.id}/slots', data=data
    )
    assert response.status_code == 302


def test_match_page_shows_one_form(page_client, page_make_tourney):
    tourney = page_make_tourney(
        StageType.ffa_simple,
        4,
        mode=TournamentMode.ffa,
        settings={'max_players_per_match': 8},
        publish=False,
    )
    (match,) = tourney.matches()

    body = page_client.get(tourney.url + f'/matches/{match.id}').get_data(
        as_text=True
    )

    assert (
        body.count(f'/matches/{match.id}/slots"')
        + body.count(f'/matches/{match.id}/slots?')
        == 1
    )
    assert 'name="participant_id_1"' in body
    assert 'name="participant_id_4"' in body
    assert body.count('Besetzung speichern') == 1


def test_one_form_sets_the_changed_slots(
    page_client, page_assert_flash, page_make_tourney
):
    tourney = page_make_tourney(
        StageType.ffa_simple,
        4,
        mode=TournamentMode.ffa,
        settings={'max_players_per_match': 8},
        publish=False,
    )
    (match,) = tourney.matches()
    slots = tourney.slots(match)
    data = {f'participant_id_{s.slot_no}': str(s.participant_id) for s in slots}

    _post(page_client, tourney, match, data)
    page_assert_flash(page_client, 'success', 'Kein Platz wurde geändert.')

    _post(page_client, tourney, match, data | {'participant_id_2': 'x'})
    page_assert_flash(page_client, 'danger', 'Ungültiger Teilnehmer.')

    _post(
        page_client,
        tourney,
        match,
        data | {'participant_id_3': '', 'participant_id_4': ''},
    )
    page_assert_flash(
        page_client, 'success', '2 Plätze im Match wurden aktualisiert.'
    )
    assert [s.participant_id for s in tourney.slots(match)] == [
        slots[0].participant_id,
        slots[1].participant_id,
        None,
        None,
    ]


def test_slots_are_locked_once_live(
    page_client, page_assert_flash, page_make_tourney
):
    tourney = page_make_tourney(count=2)
    (match,) = tourney.matches()

    _post(page_client, tourney, match, {'participant_id_1': ''})

    page_assert_flash(
        page_client, 'danger', 'Matches lassen sich nur im Entwurf zuweisen.'
    )
