"""
Admin: the automatic draw of a stage filled with qualifiers is switched
on in the stage form, and the tab "Structure" names the stages it
waits for and links to the stage on the tab "Seeding".

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import stage_service
from byceps.services.tournament.models import StageFamily, StageType
from byceps.services.tournament.stage_pairs import (
    get_stage_pairs,
    is_stage_pair_allowed,
    StagePair,
)

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_stages,
    page_text,
    tournament_path,
)


_no_stale_flashes = stage_fixtures._no_stale_flashes
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app

FIELDS = {
    'qualifier_finals_auto_generate': '1',
    'qualifier_finals_fill_missing_with_byes': '1',
    'qualifier_finals_qualifier_seeding': 'by_rank',
    'qualifier_finals_starts_at': '2026-12-28T14:00',
}


def _create_final(manager_client, tournament, manager, mode, **fields):
    source = stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination, name='Day 1', settings={}
        ),
        manager,
    ).unwrap()
    response = manager_client.post(
        f'{tournament_path(tournament)}/stages',
        data={
            'type': 'single_elimination',
            'name': 'Final',
            'result_report_mode': 'both_must_confirm',
            'participant_source_mode': mode,
            'qualifier_source_stage_ids': [str(source.id)],
            'qualifier_top_n': '2',
            **fields,
        },
    )
    stages = [
        stage for stage in get_stages(tournament) if stage.id != source.id
    ]
    return response, stages


def test_the_settings_are_stored_and_shown(
    manager_client, make_tournament, manager
):
    tournament = make_tournament()

    response, (final,) = _create_final(
        manager_client, tournament, manager, 'stage_qualifiers', **FIELDS
    )

    assert response.status_code == 302
    assert {
        key: final.settings.get(key)
        for key in (
            'auto_generate',
            'fill_missing_with_byes',
            'qualifier_seeding',
            'starts_at',
        )
    } == {
        'auto_generate': True,
        'fill_missing_with_byes': True,
        'qualifier_seeding': 'by_rank',
        'starts_at': '2026-12-28T13:00:00',  # UTC
    }
    update_form = manager_client.get(
        f'{tournament_path(tournament)}/stages/{final.id}/update'
    ).get_data(as_text=True)
    assert 'value="2026-12-28T14:00"' in update_form
    assert 'name="qualifier_finals_auto_generate" value="1" checked' in (
        update_form
    )
    stages_tab = manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    assert 'Wartet auf: Day 1' in page_text(stages_tab)
    assert f'?tab=seeding&stage_id={final.id}' in page_text(stages_tab)


@pytest.mark.parametrize(
    'main_type', [StageType.single_elimination, StageType.double_elimination]
)
def test_knockout_stages_may_be_qualifiers_by_hand(main_type):
    assert StagePair(
        family=StageFamily.duel,
        preliminary_type=StageType.single_elimination,
        main_type=main_type,
        by_hand_only=True,
    ) in get_stage_pairs(StageFamily.duel)
    assert is_stage_pair_allowed(
        StageFamily.duel, StageType.single_elimination, main_type, by_hand=True
    )


@pytest.mark.parametrize(
    ('mode', 'fields'),
    [('stage_qualifiers', {}), ('tournament', FIELDS)],
)
def test_nothing_is_stored_without_the_choice(
    manager_client, make_tournament, manager, mode, fields
):
    tournament = make_tournament()

    _, (final,) = _create_final(
        manager_client, tournament, manager, mode, **fields
    )

    assert not set(final.settings) & {
        'auto_generate',
        'fill_missing_with_byes',
        'qualifier_seeding',
        'starts_at',
    }


def test_an_invalid_start_is_refused(manager_client, make_tournament, manager):
    tournament = make_tournament()

    response, stages = _create_final(
        manager_client,
        tournament,
        manager,
        'stage_qualifiers',
        qualifier_finals_starts_at='tomorrow',
    )

    assert response.status_code == 200
    assert 'Ungültiger Start der Phase.' in page_text(response)
    assert stages == []


def test_an_unchecked_field_clears_its_setting(
    manager_client, make_tournament, manager
):
    tournament = make_tournament()
    _, (final,) = _create_final(
        manager_client, tournament, manager, 'stage_qualifiers', **FIELDS
    )
    source_ids = final.settings['qualifier_source_stage_ids']

    response = manager_client.post(
        f'{tournament_path(tournament)}/stages/{final.id}/update',
        data={
            'type': 'single_elimination',
            'name': 'Final',
            'result_report_mode': 'both_must_confirm',
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(i) for i in source_ids],
            'qualifier_top_n': '2',
            'qualifier_finals_qualifier_seeding': 'by_rank',
        },
    )

    assert response.status_code == 302
    (updated,) = [s for s in get_stages(tournament) if s.id == final.id]
    assert {
        key: updated.settings.get(key)
        for key in (
            'auto_generate',
            'fill_missing_with_byes',
            'qualifier_seeding',
            'starts_at',
        )
    } == {
        'auto_generate': None,
        'fill_missing_with_byes': None,
        'qualifier_seeding': 'by_rank',
        'starts_at': None,
    }
