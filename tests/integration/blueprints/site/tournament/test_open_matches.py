"""
The page with the open matches of all tournaments of a party.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re
from contextlib import contextmanager

from sqlalchemy import event
from sqlalchemy.engine import Engine

from byceps.services.tournament.models import StageType

from tests.helpers import generate_token, http_client
from tests.integration.services.tournament.service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
)


BASE_URL = 'http://www.acmecon.test/tournaments'

LISTED_SLUG_PATTERN = re.compile(r'data-match-url="[^"]*/([^/"]+)/matches/')

BRACKET_LABEL_PATTERN = re.compile(
    r'data-match-id="([^"]+)"[^>]*?data-match-label="([^"]+)"', re.DOTALL
)


def _live_tournament(party, admin_user, players, make_ticket_category, **spec):
    """Create a live tournament with generated matches."""
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-open-matches-',
        'Open Matches Cup ' + generate_token(),
        visible_on_site=spec.get('visible_on_site', True),
    )
    stage = _create_stage(
        party.id, tournament.id, admin_user, spec['stage_type'], 'Bracket'
    )
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament


def test_open_matches_lists_visible_tournaments_only(
    site_app, party, admin_user, make_user, make_ticket_category
):
    visible_tournament, hidden_tournament = (
        _live_tournament(
            party,
            admin_user,
            _make_users(make_user, 'OpenMatch_', 2),
            make_ticket_category,
            stage_type=StageType.single_elimination,
            visible_on_site=visible_on_site,
        )
        for visible_on_site in (True, False)
    )

    with http_client(site_app) as client:
        response = client.get(BASE_URL + '/open-matches')

    assert response.status_code == 200
    assert visible_tournament.title in response.text
    assert hidden_tournament.title not in response.text


def _open_match_labels(page_text: str, slug: str) -> dict[str, str]:
    """Return the labels on the open matches page by match ID."""
    pattern = re.compile(
        r'data-match-url="[^"]*/'
        + re.escape(slug)
        + r'/matches/([^"]+)".*?tournament-open-matches-match-label">([^<]+)<',
        re.DOTALL,
    )
    return dict(pattern.findall(page_text))


def _play_two_winner_bracket_rounds(party, tournament, admin_user) -> None:
    """Leave the final of the winner bracket and the first round of the
    loser bracket open."""
    for _ in range(2):
        matches, slots_by_match_id = _matches_with_slots(
            party.id, tournament.id
        )
        for match in matches:
            is_fed_by_losers = any(
                slot.source_outcome.value == 'loser'
                for slot in slots_by_match_id[match.id]
            )
            if match.state.value != 'ready' or is_fed_by_losers:
                continue
            assert _admin_report(
                party.id,
                tournament.id,
                match,
                admin_user,
                1,
                'open-matches-' + generate_token(),
            ).is_ok()


def test_open_matches_are_labeled_as_in_the_bracket(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _live_tournament(
        party,
        admin_user,
        _make_users(make_user, 'OpenMatch_', 8),
        make_ticket_category,
        stage_type=StageType.double_elimination,
    )
    _play_two_winner_bracket_rounds(party, tournament, admin_user)

    # In English, the shown labels equal the internal ones of the bracket.
    english = {'Accept-Language': 'en'}
    with http_client(site_app) as client:
        open_matches_response = client.get(
            BASE_URL + '/open-matches', headers=english
        )
        bracket_response = client.get(
            f'{BASE_URL}/{tournament.slug}/bracket', headers=english
        )

    bracket_labels = dict(BRACKET_LABEL_PATTERN.findall(bracket_response.text))
    open_match_labels = _open_match_labels(
        open_matches_response.text, tournament.slug
    )
    assert any(label.startswith('LB ') for label in open_match_labels.values())
    for match_id, label in open_match_labels.items():
        assert label == bracket_labels[match_id]


@contextmanager
def _count_slot_queries():
    """Count the queries that load match slots."""
    statements = []

    def record(**kwargs):
        if 'FROM tournament_match_slots' in kwargs['statement']:
            statements.append(kwargs['statement'])

    event.listen(Engine, 'before_cursor_execute', record, named=True)
    try:
        yield statements
    finally:
        event.remove(Engine, 'before_cursor_execute', record)


def test_open_matches_load_slots_once_per_tournament(
    site_app, party, admin_user, make_user, make_ticket_category
):
    tournaments = [
        _live_tournament(
            party,
            admin_user,
            _make_users(make_user, 'OpenMatch_', 2),
            make_ticket_category,
            stage_type=StageType.single_elimination,
        )
        for _ in range(2)
    ]

    with http_client(site_app) as client, _count_slot_queries() as queries:
        response = client.get(BASE_URL + '/open-matches')

    assert response.status_code == 200
    # Other tests may have left live tournaments of the party behind.
    listed_slugs = set(LISTED_SLUG_PATTERN.findall(response.text))
    assert {tournament.slug for tournament in tournaments} <= listed_slugs
    # One query for the open matches, one per tournament for the labels.
    assert len(queries) == 1 + len(listed_slugs)
