"""
After the check-in window, a participant who did not check in is shown
as "not checked in". Outside of a draft, the update form
shows registration as closed instead of a checkbox that does nothing.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournament


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


NOT_CHECKED_IN = 'nicht eingecheckt'
REGISTRATION_CLOSED = 'geschlossen: das Turnier ist gestartet'
CHECKBOX = 'name="registration_open" type="checkbox"'


def _close_checkin(tourney) -> None:
    now = datetime.utcnow()
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tourney.tournament.id)
        .values(
            checkin_open_at=now - timedelta(hours=2),
            checkin_close_at=now - timedelta(hours=1),
        )
    )
    db.session.commit()


def test_missing_checkin_is_shown_after_the_window(
    page_client, page_make_tourney
):
    tourney = page_make_tourney(count=2, generate=False)
    _close_checkin(tourney)
    (participant, _) = tourney.participants()

    overview = page_client.get(tourney.url + '?tab=participants')
    detail = page_client.get(f'{tourney.url}/participants/{participant.id}')

    assert NOT_CHECKED_IN in overview.get_data(as_text=True)
    assert NOT_CHECKED_IN in detail.get_data(as_text=True)


def test_missing_checkin_is_not_shown_during_the_window(
    page_client, page_make_tourney
):
    now = datetime.utcnow()
    tourney = page_make_tourney(
        count=2,
        generate=False,
        checkin_open_at=now - timedelta(hours=1),
        checkin_close_at=now + timedelta(hours=1),
    )

    overview = page_client.get(tourney.url + '?tab=participants')

    assert NOT_CHECKED_IN not in overview.get_data(as_text=True)


def test_settings_show_registration_closed_outside_a_draft(
    page_client, page_make_tourney
):
    draft = page_make_tourney(count=2, publish=False, generate=False)
    live = page_make_tourney(count=2, generate=False)

    draft_form = page_client.get(draft.url + '?tab=settings').get_data(
        as_text=True
    )
    live_form = page_client.get(live.url + '?tab=settings').get_data(
        as_text=True
    )

    assert CHECKBOX in draft_form
    assert REGISTRATION_CLOSED not in draft_form
    assert CHECKBOX not in live_form
    assert REGISTRATION_CLOSED in live_form
