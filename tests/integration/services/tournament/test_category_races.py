"""
The first categories of a party, created at the same time: the party
row is locked, so the default category is created once and positions
are given one after the other.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    tournament_category_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournamentCategory
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .race_helpers import count_ok, errors, run_at_once


def _create_tournament(party, admin_user):
    return tournament_service.create_tournament(
        party.id,
        'category-race-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Category Race',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    )


def _categories(party) -> list[DbTournamentCategory]:
    db.session.expire_all()
    return list(
        db.session.scalars(
            select(DbTournamentCategory).filter_by(party_id=party.id)
        ).all()
    )


def test_first_two_tournaments_of_a_party_at_once(
    admin_app, brand, make_party, admin_user
):
    party = make_party(brand)

    outcomes = run_at_once(
        admin_app, [lambda: _create_tournament(party, admin_user)] * 2
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    assert len(_categories(party)) == 1


def test_first_two_categories_of_a_party_at_once(admin_app, brand, make_party):
    party = make_party(brand)

    outcomes = run_at_once(
        admin_app,
        [
            lambda: tournament_category_service.create_tournament_category(
                party.id, 'Shooter'
            ),
            lambda: tournament_category_service.create_tournament_category(
                party.id, 'Racing'
            ),
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    positions = [category.position for category in _categories(party)]
    assert len(positions) == 2
    assert len(set(positions)) == 2
