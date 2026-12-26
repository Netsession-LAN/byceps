"""
The preliminary round of the stage builder: off by default and skipped
when the limit fits; empty placeholders are not drawn matches;
the seeding is free until the preliminary is drawn and the main
stage takes the qualifiers from then on; a seed is only "manually
overridden" if it differs; a finished tournament has no stage
actions.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace as NS

import pytest
from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament import (
    generation_participants_builder,
    stage_builder_service,
)
from byceps.services.tournament.blueprints.admin.routes_stage_builder_wizard_helpers import (
    build_default_main_state,
    skip_preliminary_if_not_needed,
)
from byceps.services.tournament.blueprints.admin.stage_builder_generation_seeds import (
    build_stage_generation_seed_rows,
)
from byceps.services.tournament.blueprints.admin.stage_generation_common import (
    count_existing_stage_matches,
)
from byceps.services.tournament.blueprints.site.common import (
    build_overview_stage_type_label,
)
from byceps.services.tournament.dbmodels import DbTournament
from byceps.services.tournament.generation_participants import (
    is_builder_preliminary_skipped,
)
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
    TournamentStatus,
)
from byceps.services.tournament.stage_builder_timing import StageTiming
from byceps.services.tournament.stage_drawn import (
    is_builder_preliminary_drawn,
    is_main_stage_seeding_locked,
)

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    generate,
    get_stages,
    publish,
    tournament_path,
)


_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app


@pytest.fixture
def planned(make_tournament, add_players, manager):
    """A duel planned with groups before a single elimination of 8, with
    12 players; return the tournament and its stages by role."""
    tournament = make_tournament()
    add_players(tournament, 12)
    stage_builder_service.build_stage_builder_plan(
        tournament.party_id,
        tournament.id,
        StageBuilderStructure(
            main_stage_type=StageType.single_elimination,
            main_stage_size=8,
            preliminary_type=StageType.round_robin_groups,
            round_robin_builder_mode='standard',
        ),
        StageTiming(
            match_duration_minutes=None,
            max_matches_per_round=None,
            break_between_rounds_minutes=None,
        ),
        manager,
    ).unwrap()
    return tournament, _stages_by_role(tournament)


def _stages_by_role(tournament) -> dict:
    return {
        stage.settings.get('builder_role'): stage
        for stage in get_stages(tournament)
        if stage.settings.get('builder_role') in {'main', 'preliminary'}
    }


def _party(tournament):
    return NS(id=tournament.party_id)


def test_the_planner_starts_without_a_preliminary_round():
    state = build_default_main_state(NS(mode=None, game=None))

    assert state['use_preliminary'] is False
    assert state['preliminary_type'] == ''


@pytest.mark.parametrize(
    ('limit', 'size', 'skipped'),
    [(8, '8', True), (4, '8', True), (16, '8', False), (None, '8', False)],
)
def test_the_preliminary_step_is_skipped_if_the_limit_fits(
    limit, size, skipped
):
    state = {'main_stage_size': size, 'use_preliminary': True}

    assert (
        skip_preliminary_if_not_needed(NS(participant_limit=limit), state)
        is skipped
    )
    assert state['use_preliminary'] is not skipped


def test_empty_placeholders_are_not_drawn_matches(planned):
    tournament, stages = planned

    count = count_existing_stage_matches(
        _party(tournament), tournament, stages['main']
    )

    assert count == 0


def test_seeding_is_free_until_the_preliminary_is_drawn(
    planned, manager, manager_client
):
    tournament, stages = planned
    main = stages['main']
    assert not is_builder_preliminary_drawn(main)
    assert not is_main_stage_seeding_locked(main)

    publish(tournament, manager)
    generate(manager_client, tournament, stages['preliminary'])

    assert is_builder_preliminary_drawn(main)
    assert is_main_stage_seeding_locked(main)
    assert not is_builder_preliminary_skipped(main)


def test_a_drawn_preliminary_is_never_skipped(monkeypatch):
    # With the preliminary drawn, the qualifiers advance, even if the
    # rest would fit into the main stage.
    stage = NS(
        settings={
            'builder_kind': 'stage_builder_v1',
            'builder_role': 'main',
            'builder_main_stage_size': 8,
            'builder_preliminary_stage_id': 'p',
        }
    )
    monkeypatch.setattr(
        generation_participants_builder,
        'is_builder_preliminary_drawn',
        lambda stage: True,
    )
    monkeypatch.setattr(
        generation_participants_builder,
        'is_stage_builder_v1_main_stage',
        lambda stage: True,
    )

    decision = (
        generation_participants_builder._decide_by_builder_main_stage_size(
            stage, [NS(id=index) for index in range(6)]
        )
    )

    assert decision is None


def test_a_seed_is_only_overridden_if_it_differs():
    participants = [NS(id=pid) for pid in 'abc']

    same = build_stage_generation_seed_rows(participants, list('abc'), {'a': 1})
    moved = build_stage_generation_seed_rows(
        participants, list('abc'), {'c': 1}
    )

    assert [row['is_manual'] for row in same] == [False, False, False]
    assert [row['is_manual'] for row in moved] == [True, True, True]


def test_a_finished_tournament_has_no_stage_actions(planned, manager_client):
    tournament, _ = planned
    db.session.execute(
        update(DbTournament)
        .where(DbTournament.id == tournament.id)
        .values(status=TournamentStatus.closed)
    )
    db.session.commit()

    response = manager_client.get(f'{tournament_path(tournament)}?tab=stages')

    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert '/stages/create' not in body
    assert '/generate' not in body


@pytest.mark.parametrize(('count', 'named'), [(12, True), (6, False)])
def test_the_site_names_preliminary_rounds_only_if_needed(
    make_tournament, add_players, manager, count, named
):
    tournament = make_tournament()
    add_players(tournament, count)
    stage_builder_service.build_stage_builder_plan(
        tournament.party_id,
        tournament.id,
        StageBuilderStructure(
            main_stage_type=StageType.single_elimination,
            main_stage_size=8,
            preliminary_type=StageType.round_robin_groups,
            round_robin_builder_mode='standard',
        ),
        StageTiming(
            match_duration_minutes=None,
            max_matches_per_round=None,
            break_between_rounds_minutes=None,
        ),
        manager,
    ).unwrap()

    label = build_overview_stage_type_label(get_stages(tournament))

    assert ('+' in label) is named
