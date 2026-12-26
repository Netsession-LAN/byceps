"""
Actions on the party level at the same time – categories, rule
templates, tournament slugs, prizes, logos – end as one of the two
orders: a value that must be unique is refused with the message the
check gives one after the other, a row changed or deleted
twice is changed or deleted once.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

import pytest
from flask_babel import gettext
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    logo_service,
    tournament_category_service,
    tournament_prize_service,
    tournament_rule_template_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentCategory,
    DbTournamentLogoAsset,
    DbTournamentPrize,
    DbTournamentSponsorLogoAsset,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    RuleTemplateBodyFormat,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)
from byceps.util.uuid import generate_uuid7

from .race_helpers import Outcome, count_ok, errors, run_at_once, run_between
from .service_test_helpers import _create_solo_duel

from tests.helpers import generate_token


MARKDOWN = RuleTemplateBodyFormat.markdown


def _refusals(outcomes: list[Outcome]) -> list[str]:
    return [
        outcome.value.unwrap_err()
        for outcome in outcomes
        if outcome.value is not None and outcome.value.is_err()
    ]


def _assert_one_refused_with(outcomes, message) -> None:
    assert errors(outcomes) == []
    assert count_ok(outcomes) == 1
    assert _refusals(outcomes) == [message]


@pytest.fixture
def own_party(make_party, brand):
    """A party of its own, so that its categories are only the test's."""
    return make_party(brand)


def test_a_category_created_twice_at_once(admin_app, own_party):
    title = 'Race ' + generate_token()

    def create():
        return tournament_category_service.create_tournament_category(
            own_party.id, title
        )

    outcomes = run_at_once(admin_app, [create, create])

    _assert_one_refused_with(
        outcomes, gettext('This category title already exists.')
    )


def test_two_categories_created_at_once_get_two_positions(admin_app, own_party):
    """The positions are given one after the other."""
    tournament_category_service.create_tournament_category(
        own_party.id, 'First'
    ).unwrap()

    outcomes = run_at_once(
        admin_app,
        [
            lambda title=title: (
                tournament_category_service.create_tournament_category(
                    own_party.id, title
                )
            )
            for title in ['Second', 'Third']
        ],
    )

    assert errors(outcomes) == []
    assert count_ok(outcomes) == 2
    positions = db.session.scalars(
        select(DbTournamentCategory.position).filter_by(party_id=own_party.id)
    ).all()
    assert sorted(positions) == [1, 2, 3]


def test_a_category_moved_down_twice_at_once(admin_app, own_party):
    """One after the other, the second move is refused at the
    bottom."""
    upper, _ = [
        tournament_category_service.create_tournament_category(
            own_party.id, title
        ).unwrap()
        for title in ['Upper', 'Lower']
    ]

    def move_down():
        return tournament_category_service.move_tournament_category_down(
            upper.id
        )

    outcomes = run_between(admin_app, move_down, move_down)

    _assert_one_refused_with(
        outcomes, gettext('The category is already at the bottom.')
    )
    titles = db.session.scalars(
        select(DbTournamentCategory.title)
        .filter_by(party_id=own_party.id)
        .order_by(DbTournamentCategory.position)
    ).all()
    assert titles == ['Lower', 'Upper']


def test_a_rule_template_created_twice_at_once(admin_app, own_party):
    """On a party of its own: other tests list the templates of the
    shared party."""
    slug = 'race-' + generate_token().lower()

    def create():
        return tournament_rule_template_service.create_tournament_rule_template(
            own_party.id, slug, 'Race Rules', MARKDOWN, 'Play fair.'
        )

    outcomes = run_at_once(admin_app, [create, create])

    _assert_one_refused_with(
        outcomes,
        gettext('This slug is already used by another rule template.'),
    )


def test_a_tournament_created_twice_at_once(admin_app, party, admin_user):
    tournament_category_service.resolve_tournament_category_id_for_party(
        party.id, None
    ).unwrap()
    db.session.commit()  # The default category exists before the race.
    slug = 'race-' + generate_token().lower()
    values = TournamentFieldValues(
        title='Race Cup',
        mode=TournamentMode.duel,
        registration_mode=RegistrationMode.solo,
    )

    def create():
        return tournament_service.create_tournament(
            party.id, slug, admin_user, values
        )

    outcomes = run_at_once(admin_app, [create, create])

    _assert_one_refused_with(outcomes, gettext('This slug is already in use.'))


@pytest.fixture
def tournament(party, admin_user):
    return _create_solo_duel(
        party.id, admin_user, 'tournament-prize-race-', 'NS Prize Race'
    )


def _create_prize(tournament, position, body):
    return lambda: tournament_prize_service.create_tournament_prize(
        tournament.id, position, MARKDOWN, body
    )


def _prize_count(tournament) -> int:
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentPrize)
        .filter_by(tournament_id=tournament.id)
    )


def test_a_prize_for_the_same_placement_created_twice_at_once(
    admin_app, tournament
):
    create = _create_prize(tournament, 1, 'A trophy')

    outcomes = run_at_once(admin_app, [create, create])

    _assert_one_refused_with(
        outcomes, gettext('There already is a prize for this placement.')
    )
    assert _prize_count(tournament) == 1


def test_two_prizes_moved_to_the_same_placement_at_once(admin_app, tournament):
    """A change to a placement that is taken meanwhile."""
    prizes = [
        _create_prize(tournament, position, f'Prize {position}')().unwrap()
        for position in [2, 3]
    ]

    outcomes = run_at_once(
        admin_app,
        [
            lambda prize=prize: (
                tournament_prize_service.update_tournament_prize(
                    prize.id, 1, MARKDOWN, prize.body
                )
            )
            for prize in prizes
        ],
    )

    _assert_one_refused_with(
        outcomes, gettext('There already is a prize for this placement.')
    )


def _assert_deleted_after(outcomes, first, unknown_message) -> None:
    """The deletion comes after the first action: after a deletion it is
    refused, after a change it deletes the changed row."""
    assert errors(outcomes) == []
    if first == 'delete':
        assert _refusals(outcomes) == [unknown_message]
    else:
        assert count_ok(outcomes) == 2


@pytest.mark.parametrize('first', ['delete', 'update'])
def test_a_prize_deleted_while_deleted_or_changed(admin_app, tournament, first):
    prize = _create_prize(tournament, 1, 'A trophy')().unwrap()
    steps = {
        'delete': lambda: tournament_prize_service.delete_tournament_prize(
            prize.id
        ),
        'update': lambda: tournament_prize_service.update_tournament_prize(
            prize.id, 1, MARKDOWN, 'A bigger trophy'
        ),
    }

    # The deletion lands between the check and the write of the first.
    outcomes = run_between(admin_app, steps[first], steps['delete'])

    _assert_deleted_after(outcomes, first, gettext('Unknown prize.'))
    assert _prize_count(tournament) == 0


def _add_tournament_logo(asset_id, party, admin_user, now):
    return DbTournamentLogoAsset(
        asset_id, party.id, f'{asset_id}.png', 'Logo', admin_user.id, now
    )


def _add_sponsor_logo(asset_id, party, admin_user, now):
    return DbTournamentSponsorLogoAsset(
        asset_id, party.id, f'{asset_id}.png', 'Logo', None, admin_user.id, now
    )


LOGOS = {
    'tournament': (
        DbTournamentLogoAsset,
        _add_tournament_logo,
        logo_service.delete_tournament_logo_asset,
        lambda asset_id, actor: logo_service.set_tournament_logo_label(
            asset_id, actor, 'Renamed'
        ),
        'Unknown tournament logo.',
    ),
    'sponsor': (
        DbTournamentSponsorLogoAsset,
        _add_sponsor_logo,
        logo_service.delete_sponsor_logo_asset,
        lambda asset_id, actor: logo_service.set_sponsor_logo_label(
            asset_id, actor, 'Renamed'
        ),
        'Unknown sponsor logo.',
    ),
}


@pytest.mark.parametrize('kind', ['tournament', 'sponsor'])
@pytest.mark.parametrize('first', ['delete', 'rename'])
def test_a_logo_deleted_while_deleted_or_renamed(
    admin_app, party, admin_user, kind, first
):
    db_class, build, delete, rename, unknown_message = LOGOS[kind]
    asset_id = generate_uuid7()
    db.session.add(build(asset_id, party, admin_user, datetime.utcnow()))
    db.session.commit()
    steps = {
        'delete': lambda: delete(asset_id),
        'rename': lambda: rename(asset_id, admin_user),
    }

    outcomes = run_between(admin_app, steps[first], steps['delete'])

    _assert_deleted_after(outcomes, first, gettext(unknown_message))
    assert db.session.get(db_class, asset_id) is None
