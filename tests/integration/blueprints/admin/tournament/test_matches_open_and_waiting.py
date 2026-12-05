"""
Admin: one count of open matches on the overview, the label of a match
that waits for its participants, and the match rows as cards on small
screens.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from byceps.services.tournament import stage_service
from byceps.services.tournament.models import MatchState, StageType

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_matches,
    page_text,
    pop_flashes,
    publish,
    tournament_path,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app


STATE_TAG_PATTERN = re.compile(r'<span class="tag[^"]*">([^<]+)</span>')


def _live_bracket_of_four(
    manager_client, make_tournament, add_players, manager
):
    """Two semi finals ready, the final without participants."""
    tournament = make_tournament()
    stage = stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='KO',
            settings={'include_consolation_final': False},
        ),
        manager,
    ).unwrap()
    add_players(tournament, 4)
    publish(tournament, manager)
    stage_fixtures.generate(manager_client, tournament, stage)
    pop_flashes(manager_client)
    return tournament, stage


def _decide_one_semi_final(manager_client, tournament, stage):
    match = next(
        m for m in get_matches(tournament, stage) if m.state == MatchState.ready
    )
    manager_client.post(
        f'{tournament_path(tournament)}/matches/{match.id}/result',
        data={'slot_1_points': '2', 'slot_2_points': '1'},
    )
    pop_flashes(manager_client)


def _state_tags(manager_client, tournament) -> list[str]:
    response = manager_client.get(f'{tournament_path(tournament)}?tab=matches')
    return [tag.strip() for tag in STATE_TAG_PATTERN.findall(response.text)]


def test_the_overview_counts_the_open_matches_once(
    manager_client, make_tournament, add_players, manager
):
    tournament, stage = _live_bracket_of_four(
        manager_client, make_tournament, add_players, manager
    )

    # the final has no participant yet: it is not open
    text = page_text(manager_client.get(tournament_path(tournament)))
    assert '2 Matches sind noch offen.' in text
    assert 'offene Matches: 2' in text

    # the final waits for its opponent: now it is open
    _decide_one_semi_final(manager_client, tournament, stage)
    text = page_text(manager_client.get(tournament_path(tournament)))
    assert '2 Matches sind noch offen.' in text
    assert 'offene Matches: 2' in text
    assert '1 Match ist noch offen.' not in text


def test_a_match_without_participants_waits_for_participants(
    manager_client, make_tournament, add_players, manager
):
    tournament, stage = _live_bracket_of_four(
        manager_client, make_tournament, add_players, manager
    )

    tags = _state_tags(manager_client, tournament)
    assert 'Wartet auf Teilnehmer' in tags
    assert 'Wartet auf Gegner' not in tags

    _decide_one_semi_final(manager_client, tournament, stage)
    tags = _state_tags(manager_client, tournament)
    assert 'Wartet auf Gegner' in tags
    assert 'Wartet auf Teilnehmer' not in tags


def test_the_match_page_names_what_the_final_waits_for(
    manager_client, make_tournament, add_players, manager
):
    tournament, stage = _live_bracket_of_four(
        manager_client, make_tournament, add_players, manager
    )
    final = next(
        m
        for m in get_matches(tournament, stage)
        if m.state == MatchState.pending
    )

    response = manager_client.get(
        f'{tournament_path(tournament)}/matches/{final.id}'
    )

    assert 'Wartet auf Teilnehmer' in page_text(response)
    assert 'Wartet auf Gegner' not in page_text(response)


def test_every_match_cell_is_named_for_the_card_layout(
    manager_client, make_tournament, add_players, manager
):
    tournament, _ = _live_bracket_of_four(
        manager_client, make_tournament, add_players, manager
    )

    html = manager_client.get(f'{tournament_path(tournament)}?tab=matches').text

    assert 'tournament-admin-card-table' in html
    row = html.split('<tr data-match-row', 2)[1].split('</tr>')[0]
    assert 'data-label="Status"' in row
    assert 'data-label="Teilnehmer"' in row
    assert 'class="tournament-admin-card-actions"' in row
