"""
Copy a tournament: settings and structure, without participants,
matches and what the drawing wrote; the copy is a hidden draft.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from uuid import uuid4

import pytest

from byceps.database import db
from byceps.services.tournament import (
    stage_builder_service,
    stage_service,
    tournament_queries,
    tournament_service,
)
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
    TournamentMode,
    TournamentStatus,
)
from byceps.services.tournament.signals import tournament_copied
from byceps.services.tournament.stage_builder_timing import StageTiming
from byceps.services.tournament.tournament_copy_service import (
    copy_stage_settings,
    copy_tournament,
)

from tests.helpers import generate_token
from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    ADMIN_BASE,
    generate,
    get_matches,
    get_stages,
    pop_flashes,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app


def _build_plan(tournament, manager, **kwargs):
    stage_builder_service.build_stage_builder_plan(
        tournament.party_id,
        tournament.id,
        StageBuilderStructure(
            main_stage_type=StageType.single_elimination,
            main_stage_size=8,
            **kwargs,
        ),
        StageTiming(
            match_duration_minutes=None,
            max_matches_per_round=None,
            break_between_rounds_minutes=None,
        ),
        manager,
    ).unwrap()


def _copy(tournament, manager, slug=None):
    return copy_tournament(
        tournament.party_id,
        tournament.id,
        manager,
        title=tournament.title + ' (copy)',
        slug=slug or 'copy-' + generate_token().lower(),
    )


def _structure(tournament) -> list[tuple]:
    """Order, type, name and settings of the stages, with the stage IDs
    replaced by their order numbers."""
    stages = get_stages(tournament)
    numbers = {str(stage.id): f'#{stage.order_no}' for stage in stages}
    return [
        (
            stage.order_no,
            stage.type,
            stage.name,
            stage.status,
            copy_stage_settings(stage.settings, numbers),
        )
        for stage in stages
    ]


def test_copy_stage_settings_maps_ids_and_drops_drawn_state():
    settings = {
        'qualifier_source_stage_ids': ['a', 'b'],
        'builder_preliminary_stage_id': 'a',
        'builder_materialized_qualifiers_per_group': 2,
        'builder_resolved_group_size_min': 4,
        'builder_name_before_split': 'Day 1',
        'host_participant_id': 'p',
        'flatout2_match_blueprints': [],
        'flatout2_round_hosts': {'1': ['p']},
        'flatout2_rounds': [{'round_no': 1, 'match_count': 2, 'races': []}],
        'qualifier_top_n': 2,
        'name': 'a',
    }

    # the rounds and races of a FlatOut 2 stage are part of the
    # structure; hosts and participants are not
    assert copy_stage_settings(settings, {'a': 'A', 'b': 'B'}) == {
        'qualifier_source_stage_ids': ['A', 'B'],
        'builder_preliminary_stage_id': 'A',
        'flatout2_rounds': [{'round_no': 1, 'match_count': 2, 'races': []}],
        'qualifier_top_n': 2,
        'name': 'A',
    }


def test_copy_stage_settings_undoes_the_split_into_groups():
    settings = {
        'builder_role': 'main',
        'builder_preliminary_stage_id': 'a',
        'builder_materialized_group_stage_ids': ['g1', 'g2'],
        'qualifier_source_stage_ids': ['g1', 'g2'],
        'qualifier_selection_mode': 'per_stage',
        'qualifier_top_n': 2,
        'builder_auto_qualifier_count': False,
    }

    assert copy_stage_settings(settings, {'a': 'A'}) == {
        'builder_role': 'main',
        'builder_preliminary_stage_id': 'A',
        'qualifier_source_stage_ids': ['A'],
        'qualifier_selection_mode': 'per_group',
        'qualifier_top_n': 1,
        'builder_auto_qualifier_count': True,
    }


def test_copy_is_a_hidden_draft_with_the_settings(
    make_tournament, add_players, manager
):
    source = make_tournament(
        game='Rocket League',
        participant_limit=16,
        starts_at=datetime(2027, 3, 6, 15, 0),
        coin_cost=3,
    )
    add_players(source, 4)

    copy = _copy(source, manager).unwrap()

    assert copy.id != source.id
    assert copy.title == 'Stage Cup (copy)'
    assert copy.status == TournamentStatus.draft
    assert not copy.visible_on_site
    assert not copy.registration_open
    for field in (
        'game',
        'mode',
        'registration_mode',
        'participant_limit',
        'starts_at',
        'coin_cost',
        'category_id',
    ):
        assert getattr(copy, field) == getattr(source, field), field
    assert (
        tournament_queries.get_participants_for_tournament(
            copy.party_id, copy.id
        )
        == []
    )


def test_copy_of_a_drawn_template_has_the_structure_only(
    make_tournament, add_players, manager, manager_client
):
    source = make_tournament()
    add_players(source, 12)
    _build_plan(
        source,
        manager,
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode='standard',
    )
    before = _structure(source)
    preliminary = min(get_stages(source), key=lambda stage: stage.order_no)
    assert generate(manager_client, source, preliminary).status_code == 302
    pop_flashes(manager_client)
    assert len(get_stages(source)) > len(before)

    copy = _copy(source, manager).unwrap()

    # as before the drawing, with the name of the preliminary round
    assert _structure(copy) == before
    assert get_matches(copy) == []

    # the copy can be drawn on its own
    add_players(copy, 12)
    copied_preliminary = get_stages(copy)[0]
    assert generate(manager_client, copy, copied_preliminary).status_code == 302
    pop_flashes(manager_client)
    assert get_matches(copy)
    assert get_matches(source) != get_matches(copy)


def test_copy_of_a_split_drawn_before_names_the_preliminary_round(
    make_tournament, add_players, manager, manager_client
):
    """A split drawn before the name was kept gets the name the stage
    builder gives a preliminary round."""
    source = make_tournament()
    add_players(source, 12)
    _build_plan(
        source,
        manager,
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode='standard',
    )
    preliminary = min(get_stages(source), key=lambda stage: stage.order_no)
    assert generate(manager_client, source, preliminary).status_code == 302
    pop_flashes(manager_client)
    db_preliminary = db.session.get(DbTournamentStage, preliminary.id)
    settings = dict(db_preliminary.settings_json)
    del settings['builder_name_before_split']
    db_preliminary.settings_json = settings
    db.session.commit()

    copy = _copy(source, manager).unwrap()

    assert get_stages(copy)[0].name == 'Vorrunde'


def test_copy_keeps_the_rounds_of_a_flatout2_stage(make_tournament, manager):
    source = make_tournament(mode=TournamentMode.ffa)
    rounds = [
        {
            'round_no': 1,
            'display_title': 'FlatOut 2',
            'match_count': 2,
            'race_count': 1,
            'races': [{'mode': 'single_race', 'track': 't', 'vehicle': 'v'}],
        }
    ]
    stage_service.create_stage(
        source.party_id,
        source.id,
        stage_service.StageDetails(
            type=StageType.ffa_flatout2_single_elimination,
            name='FlatOut 2',
            settings={
                'flatout2_manual_stage': True,
                'flatout2_rounds': rounds,
                'flatout2_match_blueprints': {'1:1': {'participant_ids': []}},
            },
        ),
        manager,
    ).unwrap()

    copy = _copy(source, manager).unwrap()

    (stage,) = get_stages(copy)
    assert stage.settings['flatout2_rounds'] == rounds
    assert 'flatout2_match_blueprints' not in stage.settings


def test_copy_links_a_chain_of_stages_to_the_copies(make_tournament, manager):
    source = make_tournament()
    days = [
        stage_service.create_stage(
            source.party_id,
            source.id,
            stage_service.StageDetails(
                type=StageType.round_robin_groups,
                name=f'Day {number}',
                settings={'group_size': 4},
            ),
            manager,
        ).unwrap()
        for number in (1, 2)
    ]
    stage_service.create_stage(
        source.party_id,
        source.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Final day',
            settings={
                'participant_source_mode': 'stage_qualifiers',
                'qualifier_source_stage_ids': [str(day.id) for day in days],
                'qualifier_selection_mode': 'per_stage',
                'qualifier_top_n': 2,
            },
        ),
        manager,
    ).unwrap()

    copy = _copy(source, manager).unwrap()

    copied = get_stages(copy)
    final_day = copied[-1]
    assert final_day.settings['qualifier_source_stage_ids'] == [
        str(stage.id) for stage in copied[:2]
    ]
    assert _structure(copy) == _structure(source)


def test_copy_sends_the_signal(make_tournament, manager):
    source = make_tournament()
    received = []

    def receiver(sender, **kwargs):
        received.append(kwargs)

    with tournament_copied.connected_to(receiver):
        copy = _copy(source, manager).unwrap()

    (kwargs,) = received
    assert kwargs['source_tournament_id'] == source.id
    assert kwargs['db_tournament'].id == copy.id


def test_copy_refuses_unknown_tournament_and_taken_slug(
    make_tournament, manager
):
    source = make_tournament()

    unknown = copy_tournament(
        source.party_id, uuid4(), manager, title='X', slug='x-unknown'
    )
    taken = _copy(source, manager, slug=source.slug)

    assert unknown.unwrap_err() == 'Unbekanntes Turnier.'
    assert taken.is_err()


def _copy_url(party_id) -> str:
    return f'{ADMIN_BASE}/for_party/{party_id}/copy'


def test_create_page_offers_the_copy(manager_client, make_tournament):
    source = make_tournament()

    response = manager_client.get(
        f'{ADMIN_BASE}/for_party/{source.party_id}/create'
    )

    body = response.get_data(as_text=True)
    assert 'Vorhandenes Turnier kopieren' in body
    assert f'<option value="{source.id}">Stage Cup</option>' in body


def test_copy_route_creates_the_copy(manager_client, make_tournament):
    source = make_tournament()

    response = manager_client.post(
        _copy_url(source.party_id),
        data={'source_tournament_id': str(source.id)},
    )

    assert response.status_code == 302
    copy_id = response.location.rsplit('/', 1)[1]
    copy = tournament_service.find_tournament_for_party(
        source.party_id, copy_id
    )
    assert copy.title == 'Stage Cup (Kopie)'
    assert copy.slug.startswith('stage-cup-kopie')
    assert pop_flashes(manager_client) == [
        'Turnier „Stage Cup (Kopie)“ wurde als Kopie angelegt.'
    ]


@pytest.mark.parametrize('value', ['', 'nope', str(uuid4())])
def test_copy_route_refuses_bad_input(manager_client, make_tournament, value):
    source = make_tournament()

    response = manager_client.post(
        _copy_url(source.party_id), data={'source_tournament_id': value}
    )

    assert response.status_code == 302
    assert response.location.endswith(f'/for_party/{source.party_id}/create')
    assert pop_flashes(manager_client)
