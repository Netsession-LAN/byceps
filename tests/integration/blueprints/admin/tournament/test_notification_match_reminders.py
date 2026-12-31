"""
The button "Remind" in the Matches tab and on the page of a ready
match, and who may use it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournamentAuditLog


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


def _remind_url(tourney, match) -> str:
    return f'{tourney.url}/matches/{match.id}/remind'


def _reminder_count(match) -> int:
    return len(
        db.session.scalars(
            select(DbTournamentAuditLog).filter_by(
                object_id=match.id, action='match_reminder_sent'
            )
        ).all()
    )


def test_ready_matches_offer_to_remind(page_client, page_make_tourney):
    tourney = page_make_tourney(count=4)
    ready, *_ = tourney.open_matches()
    pending = next(m for m in tourney.matches() if m.state.value == 'pending')

    tab = page_client.get(f'{tourney.url}?tab=matches').get_data(as_text=True)
    ready_page = page_client.get(f'{tourney.url}/matches/{ready.id}')
    pending_page = page_client.get(f'{tourney.url}/matches/{pending.id}')

    assert f'/matches/{ready.id}/remind' in tab
    assert f'/matches/{pending.id}/remind' not in tab
    assert 'data-match-remind' in ready_page.get_data(as_text=True)
    assert 'data-match-remind' not in pending_page.get_data(as_text=True)


def test_remind_from_the_matches_tab_and_the_match_page(
    page_client, page_make_tourney
):
    tourney = page_make_tourney(count=4)
    first, second, *_ = tourney.open_matches()

    from_tab = page_client.post(_remind_url(tourney, first))
    from_page = page_client.post(
        _remind_url(tourney, second),
        data={'return_to': 'match', 'parent_return_to': 'matches'},
    )
    twice = page_client.post(_remind_url(tourney, second))

    assert from_tab.status_code == 302
    assert from_tab.location.endswith('tab=matches')
    assert from_page.status_code == 302
    assert f'/matches/{second.id}' in from_page.location
    assert twice.status_code == 302
    assert _reminder_count(first) == 1
    assert _reminder_count(second) == 1


def test_viewers_may_not_remind(page_viewer_client, page_make_tourney):
    tourney = page_make_tourney(count=2)
    match, *_ = tourney.open_matches()

    tab = page_viewer_client.get(f'{tourney.url}?tab=matches')
    response = page_viewer_client.post(_remind_url(tourney, match))

    assert '/remind' not in tab.get_data(as_text=True)
    assert response.status_code == 403
    assert _reminder_count(match) == 0
