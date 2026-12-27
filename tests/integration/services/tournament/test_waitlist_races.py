"""
The waiting list moves under the exclusive lock of the tournament:
two deregistrations at the same time let two move up, once each; a
deregistration at the same time as the start leaves a consistent
field.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.database import db
from byceps.services.tournament import (
    registration_service,
    tournament_lifecycle_service,
)

from .race_helpers import errors, run_at_once
from .waitlist_helpers import (
    field_ids,
    make_players,
    make_waitlist_tournament,
    register,
    waiting_ids,
)


def test_two_deregistrations_at_once(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 5)
    tournament, _ = make_waitlist_tournament(party, admin_user, limit=3)
    entered = [register(party, tournament, player).id for player in players]

    def deregister(player):
        return lambda: registration_service.deregister_user(
            party.id, tournament.id, player
        )

    outcomes = run_at_once(
        admin_app, [deregister(players[0]), deregister(players[1])]
    )
    db.session.expire_all()

    assert errors(outcomes) == []
    assert all(outcome.ok for outcome in outcomes)
    assert field_ids(party, tournament) == entered[2:]
    assert waiting_ids(tournament) == []


def test_deregistration_at_once_with_the_start(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    players = make_players(party, make_user, make_ticket_category, 3)
    tournament, _ = make_waitlist_tournament(party, admin_user)
    entered = [register(party, tournament, player).id for player in players]

    outcomes = run_at_once(
        admin_app,
        [
            lambda: registration_service.deregister_user(
                party.id, tournament.id, players[0]
            ),
            lambda: tournament_lifecycle_service.publish_tournament(
                party.id, tournament.id, admin_user
            ),
        ],
    )
    db.session.expire_all()

    assert errors(outcomes) == []
    deregistered, published = (outcome.ok for outcome in outcomes)
    assert published
    if deregistered:  # before the start: the one waiting has moved up
        assert field_ids(party, tournament) == entered[1:]
        assert waiting_ids(tournament) == []
    else:  # after the start: refused, nothing has moved
        assert field_ids(party, tournament) == entered[:2]
        assert waiting_ids(tournament) == [entered[2]]
