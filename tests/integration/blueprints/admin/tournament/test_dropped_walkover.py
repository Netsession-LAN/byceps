"""
A match in review because a participant has withdrawn is decided with
one click: the side that is still in the tournament wins by walkover.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import MatchState, ParticipantStatus


pytest_plugins = ['tests.integration.blueprints.admin.tournament.page_fixtures']


BUTTON_PATTERN = re.compile(r'name="winner_slot" value="(\d)">')


def _send_to_review_for_dropped(match, dropped_participant_id) -> None:
    db.session.execute(
        update(DbTournamentParticipant)
        .where(DbTournamentParticipant.id == dropped_participant_id)
        .values(status=ParticipantStatus.dropped.value)
    )
    db.session.execute(
        update(DbTournamentMatch)
        .where(DbTournamentMatch.id == match.id)
        .values(
            state=MatchState.needs_admin_review.value,
            dispute_reason_code='participant_dropped',
        )
    )
    db.session.commit()


def test_the_remaining_side_wins_with_one_click(
    page_client, page_assert_flash, page_make_tourney
):
    tourney = page_make_tourney(count=4)
    match = tourney.open_matches()[0]
    slot_1, _ = tourney.slots(match)
    _send_to_review_for_dropped(match, slot_1.participant_id)
    match_url = tourney.url + f'/matches/{match.id}'

    page = page_client.get(match_url).get_data(as_text=True)

    assert BUTTON_PATTERN.findall(page) == ['2']
    version = tourney.match(match.id).lock_version
    response = page_client.post(
        match_url + '/walkover',
        data={
            'return_to': 'match',
            'idempotency_key': f'one-click-v{version}',
            'winner_slot': '2',
            'comment': 'Der Gegner hat sich zurückgezogen.',
        },
    )
    assert response.status_code == 302
    page_assert_flash(
        page_client, 'success', 'Kampfloser Sieg wurde gespeichert.'
    )
    decided = tourney.match(match.id)
    assert decided.state == MatchState.completed
