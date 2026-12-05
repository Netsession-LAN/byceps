"""
Admin: the generation form at the same time as a participant enters
draws the bracket like one of the two orders.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest
from sqlalchemy import func, select

from byceps.database import db
from byceps.services.ticketing import (
    ticket_creation_service,
    ticket_user_management_service,
)
from byceps.services.tournament import (
    participant_admin_addition,
    registration_service,
    stage_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import MatchState, StageType

from tests.helpers import generate_token
from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    seeding_url,
    auto_seed_form_data,
    pop_flashes,
    tournament_path,
)
from tests.integration.services.tournament.race_helpers import (
    errors,
    run_between,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app


@pytest.fixture
def make_field(make_tournament, add_players, manager):
    def _make_field(count):
        tournament = make_tournament()
        add_players(tournament, count)
        stage = stage_service.create_stage(
            tournament.party_id,
            tournament.id,
            stage_service.StageDetails(
                type=StageType.single_elimination, name='KO', settings={}
            ),
            manager,
        ).unwrap()
        url = f'{tournament_path(tournament)}/stages/{stage.id}/generate'
        return tournament, stage, url

    return _make_field


def _bracket(stage) -> tuple[int, int, int]:
    """Participants in the bracket, matches, completed matches."""
    db.session.expire_all()
    participant_count = db.session.scalar(
        select(func.count(func.distinct(DbTournamentMatchSlot.participant_id)))
        .join(DbTournamentMatch)
        .filter(DbTournamentMatch.stage_id == stage.id)
    )
    match_count = db.session.scalar(
        select(func.count())
        .select_from(DbTournamentMatch)
        .filter_by(stage_id=stage.id)
    )
    completed_count = db.session.scalar(
        select(func.count())
        .select_from(DbTournamentMatch)
        .filter_by(stage_id=stage.id, state=MatchState.completed.value)
    )
    return participant_count, match_count, completed_count


def _form_data(client, url) -> dict:
    form = client.get(seeding_url(url))
    assert form.status_code == 200, pop_flashes(client)
    return auto_seed_form_data(form)


def _generated(response) -> bool:
    """Whether the form generated the matches (and redirected to the
    stage) rather than showing itself again with an error."""
    return response.status_code == 302


def _one_after_the_other(
    client, make_field, enter_way, count, *, newcomer, manager, enter_first
):
    """The outcomes and the bracket of the form (with the values it
    offered before) and the entry, in that order or the other."""
    tournament, stage, url = make_field(count)
    data = _form_data(client, url)
    enter = _enter(enter_way, tournament, newcomer, manager)
    entered = enter().is_ok() if enter_first else None
    generated = _generated(client.post(url, data=data))
    if not enter_first:
        entered = enter().is_ok()
    pop_flashes(client)
    return generated, entered, _bracket(stage)


def _newcomer(make_user, ticket_category):
    user = make_user('U_New_' + generate_token())
    ticket = ticket_creation_service.create_ticket(ticket_category, user)
    ticket_user_management_service.appoint_user(ticket.id, user, user).unwrap()
    return user


def _enter(way, tournament, user, manager):
    if way == 'register':
        return lambda: registration_service.register_user(
            tournament.party_id, tournament.id, user
        )
    return lambda: participant_admin_addition.add_user_participant_by_admin(
        tournament.party_id, tournament.id, user, manager
    )


@pytest.mark.parametrize('count', [2, 3])
@pytest.mark.parametrize('way', ['register', 'admin_add'])
def test_the_generation_form_while_a_participant_enters(
    tourney_app,
    manager_client,
    manager,
    make_field,
    make_user,
    ticket_category,
    way,
    count,
):
    """The outcome is that of one of the two orders: the form and the
    entry, or the entry and the form (with the values it offered before
    the entry) – never a bracket drawn for one field and filled with
    the other."""
    orders = {
        _one_after_the_other(
            manager_client,
            make_field,
            way,
            count,
            newcomer=_newcomer(make_user, ticket_category),
            manager=manager,
            enter_first=enter_first,
        )
        for enter_first in (False, True)
    }
    tournament, stage, url = make_field(count)
    data = _form_data(manager_client, url)
    newcomer = _newcomer(make_user, ticket_category)

    # The newcomer enters right after the form has written its first
    # row (without a lock: in the middle of the generation).
    outcomes = run_between(
        tourney_app,
        lambda: manager_client.post(url, data=data),
        _enter(way, tournament, newcomer, manager),
    )
    pop_flashes(manager_client)

    assert errors(outcomes) == []
    form_outcome, entry_outcome = outcomes
    outcome = (
        _generated(form_outcome.value),
        entry_outcome.ok,
        _bracket(stage),
    )
    assert outcome in orders
