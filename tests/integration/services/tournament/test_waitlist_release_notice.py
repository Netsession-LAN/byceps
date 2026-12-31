"""
Whoever is still waiting when the field is drawn can be told that no
place has become free: the waiting list sends its signal then, if the
tournament asks for it. The switch is off by default.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament.waitlist import (
    waitlist_queries,
    waitlist_service,
)
from byceps.services.tournament.waitlist.signals import waitlist_released

from .service_test_helpers import _generate_matches, _publish
from .waitlist_helpers import make_players, make_waitlist_tournament, register


@pytest.fixture
def announced():
    sent = []

    def receiver(_sender, **kwargs):
        sent.append(kwargs)

    waitlist_released.connect(receiver)
    yield sent
    waitlist_released.disconnect(receiver)


def _draw(party, admin_user, notify_released):
    tournament, stage = make_waitlist_tournament(party, admin_user)
    assert waitlist_service.set_enabled(
        party.id, tournament.id, True, admin_user, notify_released
    ).is_ok()
    return tournament, stage


def test_those_left_without_a_place_are_announced_if_asked(
    admin_app, party, admin_user, make_user, make_ticket_category, announced
):
    players = make_players(party, make_user, make_ticket_category, 4)
    tournament, stage = _draw(party, admin_user, notify_released=True)
    entered = [register(party, tournament, player) for player in players]
    _publish(party.id, tournament.id, admin_user)

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert [
        (a['tournament_id'], a['user_id'], a['participant_id'])
        for a in announced
    ] == [
        (tournament.id, players[2].id, entered[2].id),
        (tournament.id, players[3].id, entered[3].id),
    ]
    assert all(a['occurred_at'] is not None for a in announced)


def test_nobody_is_announced_by_default(
    admin_app, party, admin_user, make_user, make_ticket_category, announced
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, stage = make_waitlist_tournament(party, admin_user)
    for player in players:
        register(party, tournament, player)
    _publish(party.id, tournament.id, admin_user)

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert not waitlist_queries.is_release_notice_enabled(tournament.id)
    assert announced == []


def test_nobody_is_announced_if_nobody_waits(
    admin_app, party, admin_user, make_user, make_ticket_category, announced
):
    players = make_players(party, make_user, make_ticket_category, 2)
    tournament, stage = _draw(party, admin_user, notify_released=True)
    for player in players:
        register(party, tournament, player)
    _publish(party.id, tournament.id, admin_user)

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert announced == []


def test_the_switch_follows_the_waiting_list(admin_app, party, admin_user):
    tournament, _ = make_waitlist_tournament(party, admin_user, enabled=False)
    tournament_id = tournament.id

    def switch(enabled, notify_released):
        assert waitlist_service.set_enabled(
            party.id, tournament_id, enabled, admin_user, notify_released
        ).is_ok()
        return waitlist_queries.is_release_notice_enabled(tournament_id)

    assert not waitlist_queries.is_release_notice_enabled(tournament_id)
    assert switch(True, True)
    assert not switch(True, False)
    assert switch(True, True)
    assert switch(True, True)
    # Without the waiting list, nobody waits to be told.
    assert not switch(False, True)
    assert not switch(True, False)
