"""
Tickets from the shop: the ticket of a paid order enters its user, and
canceling the order (which revokes the ticket) withdraws them.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.shop.order import order_command_service
from byceps.services.ticketing import ticket_service

from tests.helpers.shop import create_ticket_product, place_order

from .ticket_entry_helpers import (
    active_user_ids,
    assign_category,
    create_category,
    create_tournament,
    entered_ticket_ids,
    make_players,
    reconcile,
)


@pytest.fixture()
def shop(make_brand, make_email_config, make_shop):
    brand = make_brand()
    make_email_config(brand.id, sender_address='noreply@acmecon.test')
    return make_shop(brand)


@pytest.fixture()
def storefront(shop, make_order_number_sequence, make_storefront):
    sequence = make_order_number_sequence(shop.id)
    return make_storefront(shop.id, sequence.id)


def test_canceling_the_order_withdraws_the_ticket_user(
    party,
    admin_user,
    make_user,
    make_ticket_category,
    make_orderer,
    shop,
    storefront,
):
    tournament = create_tournament(party, admin_user)
    category = create_category(party, make_ticket_category)
    product = create_ticket_product(shop.id, category.id)
    [player] = make_players(make_user, 1)
    order = place_order(shop, storefront, make_orderer(player), [(product, 1)])
    assign_category(party, tournament, category, admin_user)

    assert order_command_service.mark_order_as_paid(
        order.id, 'bank_transfer', admin_user
    ).is_ok()
    reconcile(party, tournament, admin_user)
    [ticket] = ticket_service.get_tickets_created_by_order(order.order_number)

    assert active_user_ids(tournament) == [player.id]
    assert entered_ticket_ids(tournament) == [ticket.id]

    assert order_command_service.cancel_order(
        order.id, admin_user, 'changed plans'
    ).is_ok()
    reconciliation = reconcile(party, tournament, admin_user)

    assert len(reconciliation.withdrawals) == 1
    assert active_user_ids(tournament) == []
