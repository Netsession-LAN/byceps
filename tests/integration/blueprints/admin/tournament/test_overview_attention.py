"""
The overview of a tournament lists the matches that need the admins
apart from the results that count; an overdue confirmation is named
and warned about.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
)
from byceps.services.tournament.models import MatchState
from byceps.util.uuid import generate_uuid7


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


SCORE = {'display': '7:3', 'slots': {'1': 7, '2': 3}}
WARNING = (
    'Bei 1 Match ist die Frist für die Bestätigung abgelaufen, es ist '
    'aber noch nicht in Klärung. Prüfe, ob die Turnier-Timer laufen.'
)


def _set_state(match, state, *, deadline=None, reason_code=None) -> None:
    db.session.execute(
        update(DbTournamentMatch)
        .where(DbTournamentMatch.id == match.id)
        .values(
            state=state.value,
            confirmation_deadline_at=deadline,
            dispute_reason_code=reason_code,
        )
    )
    db.session.add(
        DbTournamentMatchResult(
            generate_uuid7(),
            match.id,
            datetime.utcnow(),
            winner_slot=1,
            score_json=SCORE,
        )
    )
    db.session.commit()


@pytest.fixture
def tourney(page_make_tourney):
    """Eight players: four open first-round matches."""
    tourney = page_make_tourney(count=8)
    review, overdue, waiting, _ = tourney.open_matches()
    now = datetime.utcnow()
    _set_state(
        review,
        MatchState.needs_admin_review,
        reason_code='conflicting_reports',
    )
    _set_state(
        overdue,
        MatchState.pending_confirmation,
        deadline=now - timedelta(minutes=5),
    )
    _set_state(
        waiting,
        MatchState.pending_confirmation,
        deadline=now + timedelta(hours=1),
    )
    return tourney


def test_the_overview_lists_what_needs_the_admins(page_client, tourney):
    page = page_client.get(tourney.url).get_data(as_text=True)

    assert 'Braucht dich' in page
    assert 'Bestätigung überfällig' in page
    assert WARNING in page
    # No result counts yet: none of the matches is completed.
    assert '7:3' not in page


def test_an_overdue_match_needs_the_admins(page_client, tourney):
    now = datetime.utcnow()
    (overdue,) = [
        match
        for match in tourney.matches()
        if match.confirmation_deadline_at is not None
        and match.confirmation_deadline_at < now
    ]

    page = page_client.get(tourney.url + f'/matches/{overdue.id}').get_data(
        as_text=True
    )

    assert (
        'Die Frist für die Bestätigung ist abgelaufen. Übernimm eine Meldung '
        'oder trage das Ergebnis ein.'
    ) in page
