"""
Waiting list at the end of the check-in and at the draw: those waiting
who have checked in take the places of those who have not; whoever is
still waiting when the field is drawn leaves with the coins and is
never drawn. Those waiting pay when they register.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    checkin_ending,
    checkin_service,
    coin_service,
    match_queries,
    registration_service,
)
from byceps.services.tournament.models import CoinRefundPolicy

from .service_test_helpers import _coins, _generate_matches, _publish
from .waitlist_helpers import (
    field_ids,
    make_players,
    make_waitlist_tournament,
    open_checkin,
    participant_status,
    register,
    waiting_ids,
)


@pytest.fixture
def coin_party(isolated_party, admin_user):
    assert coin_service.configure_coin_settings(
        isolated_party.id,
        admin_user,
        enabled=True,
        default_coin_amount=10,
        ticket_category_coin_amounts={},
    ).is_ok()
    return isolated_party


def _drawn_ids(party, tournament) -> set:
    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    slots_by_match_id = match_queries.get_match_slots(
        {match.id for match in matches}
    )
    return {
        slot.participant_id
        for slots in slots_by_match_id.values()
        for slot in slots
        if slot.participant_id is not None
    }


def test_those_checked_in_take_the_places_of_those_who_did_not(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 4)
    tournament, stage = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players]
    _publish(party.id, tournament.id, admin_user)
    open_checkin(tournament.id)
    # In the field, only the first checks in; of those waiting, the last.
    for player in players[0], players[3]:
        checkin_service.check_in(party.id, tournament.id, player).unwrap()

    checkin_ending.end_checkin_now(party.id, tournament.id, admin_user).unwrap()

    assert waiting_ids(tournament) == [entered[2]]
    assert entered[3] in field_ids(party, tournament)

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert _drawn_ids(party, tournament) == {entered[0], entered[3]}
    assert waiting_ids(tournament) == []
    assert participant_status(entered[2]) == 'dropped'


def test_whoever_still_waits_at_the_draw_is_never_drawn(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, stage = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players]
    _publish(party.id, tournament.id, admin_user)

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert _drawn_ids(party, tournament) == set(entered[:2])
    assert participant_status(entered[2]) == 'dropped'
    assert waiting_ids(tournament) == []


def test_no_registration_on_the_waiting_list_after_the_draw(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, stage = make_waitlist_tournament(party, admin_user)
    for player in players[:2]:
        register(party, tournament, player)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    result = registration_service.register_user(
        party.id, tournament.id, players[2]
    )

    assert result.is_err()
    assert waiting_ids(tournament) == []


@pytest.mark.parametrize(
    'policy', [CoinRefundPolicy.until_start, CoinRefundPolicy.until_first_match]
)
def test_waiting_pay_and_get_back_when_they_do_not_move_up(
    admin_app,
    coin_party,
    admin_user,
    make_user,
    make_ticket_category,
    policy,
):
    party = coin_party
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, stage = make_waitlist_tournament(
        party, admin_user, coin_cost=3, coin_refund_policy=policy
    )
    for player in players:
        register(party, tournament, player)
    assert _coins(party, players[2]) == 7  # paid while waiting
    _publish(party.id, tournament.id, admin_user)

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    assert _coins(party, players[2]) == 10
    assert _coins(party, players[0]) == 7


def test_leaving_the_waiting_list_gives_the_coins_back(
    admin_app, coin_party, admin_user, make_user, make_ticket_category
):
    party = coin_party
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, _ = make_waitlist_tournament(party, admin_user, coin_cost=3)
    for player in players:
        register(party, tournament, player)

    registration_service.deregister_user(
        party.id, tournament.id, players[2]
    ).unwrap()

    assert _coins(party, players[2]) == 10
