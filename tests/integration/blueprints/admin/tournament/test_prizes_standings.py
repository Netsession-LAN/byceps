"""
The tab "Final standings and prizes": the standings with the prize of
each place next to it, provisional until the tournament is completed.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    tournament_lifecycle_service,
    tournament_prize_service,
)
from byceps.services.tournament.models import (
    MatchState,
    RuleTemplateBodyFormat,
    StageType,
    TournamentMode,
)

from tests.helpers import generate_token
from tests.integration.services.tournament.service_test_helpers import (
    _report_as_admin,
)


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _tab(client, tourney) -> str:
    response = client.get(tourney.url + '?tab=prizes')
    assert response.status_code == 200
    return response.get_data(as_text=True)


def _play_all(tourney, manager) -> None:
    while ready := [
        m for m in tourney.open_matches() if m.state == MatchState.ready
    ]:
        for match in ready:
            _report_as_admin(
                tourney.party.id,
                tourney.tournament.id,
                match.id,
                manager,
                idempotency_key=generate_token(),
                winner_slot=1,
                score={'display': '2:0', 'slots': {'1': 2, '2': 0}},
            ).unwrap()


def _add_prize(tourney, position, body) -> None:
    tournament_prize_service.create_tournament_prize(
        tourney.tournament.id, position, RuleTemplateBodyFormat.markdown, body
    ).unwrap()


def test_without_results_there_are_no_standings(page_client, page_make_tourney):
    tourney = page_make_tourney(count=4)

    body = _tab(page_client, tourney)

    assert 'Noch keine Ergebnisse.' in body
    assert 'tournament-admin-standings-table' not in body


def test_standings_are_provisional_while_running(
    page_client, page_manager, page_make_tourney
):
    tourney = page_make_tourney(count=4)
    _add_prize(tourney, 1, 'A **trophy**')
    first = tourney.open_matches()[0]
    _report_as_admin(
        tourney.party.id,
        tourney.tournament.id,
        first.id,
        page_manager,
        idempotency_key=generate_token(),
        winner_slot=1,
        score={'display': '2:0', 'slots': {'1': 2, '2': 0}},
    ).unwrap()

    body = _tab(page_client, tourney)

    assert 'tournament-admin-standings-table' in body
    assert 'Vorläufiger Stand' in body


@pytest.mark.parametrize(
    ('stage_type', 'mode', 'settings'),
    [
        (StageType.single_elimination, TournamentMode.duel, {}),
        (StageType.double_elimination, TournamentMode.duel, {}),
        (StageType.league, TournamentMode.duel, {}),
        (
            StageType.ffa_simple,
            TournamentMode.ffa,
            {'max_players_per_match': 8},
        ),
    ],
)
def test_completed_tournament_shows_places_with_prizes(
    page_client, page_manager, page_make_tourney, stage_type, mode, settings
):
    tourney = page_make_tourney(stage_type, 4, mode=mode, settings=settings)
    _add_prize(tourney, 1, 'A **trophy**')
    _add_prize(tourney, 2, '<p>A mouse</p>')
    if mode == TournamentMode.ffa:
        _report_ffa(page_client, tourney)
    else:
        _play_all(tourney, page_manager)
    tournament_lifecycle_service.close_tournament(
        tourney.party.id, tourney.tournament.id, page_manager
    ).unwrap()

    body = _tab(page_client, tourney)

    assert 'Vorläufiger Stand' not in body
    rows = body.split('tournament-admin-standings-table', 1)[1]
    rows = rows.split('</table>', 1)[0]
    assert rows.count('<tr>') == 1 + 4
    # the prize texts as on the website: Markdown rendered, not raw
    assert 'A <strong>trophy</strong>' in rows
    assert '**trophy**' not in rows
    assert 'A mouse' in rows


def _report_ffa(client, tourney) -> None:
    (match,) = tourney.matches()
    data = {'idempotency_key': generate_token()}
    for slot in tourney.slots(match):
        data[f'placement_slot_{slot.slot_no}'] = str(slot.slot_no)
        data[f'kills_slot_{slot.slot_no}'] = '0'
    response = client.post(
        tourney.url + f'/matches/{match.id}/result', data=data
    )
    assert response.status_code == 302
