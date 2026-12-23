"""
Admin: the template "Knockout preliminary round + knockout" creates the
same stages as the former stage builder with the knockout preliminary
round; it is offered, but not preselected.

`data/knockout_preliminary_template_snapshots.json` holds what the
former stage builder stored for every case (recorded once with it): the
stages in order with type, name, status, settings (stage IDs replaced by
`#<order number>`) and the number of matches.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import json
from pathlib import Path

from flask_babel import force_locale
import pytest

from byceps.services.tournament import stage_service

from byceps.services.tournament.knockout_preliminary.template import (
    OPTION_NAME,
    PLAY_OUT_WITH_THIRD_PLACE,
    STOP,
    TEMPLATE_KEY,
    to_settings,
)
from byceps.services.tournament.models import StageType
from byceps.services.tournament.stage_service import StageDetails
from byceps.services.tournament.stage_template_models import (
    StageTemplateRequest,
)
from byceps.services.tournament.stage_templates import get_stage_template

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_matches,
    get_stages,
    page_text,
    tournament_path,
)


# shared fixtures
_no_stale_flashes = stage_fixtures._no_stale_flashes
add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
manager_client = stage_fixtures.manager_client
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app

EXPECTED = json.loads(
    (
        Path(__file__).parent
        / 'data'
        / 'knockout_preliminary_template_snapshots.json'
    ).read_text(encoding='utf-8')
)

MAIN_STAGE_TYPES = {
    'se': StageType.single_elimination.value,
    'de': StageType.double_elimination.value,
}


def _normalize(value, ids):
    if isinstance(value, dict):
        return {key: _normalize(item, ids) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize(item, ids) for item in value]
    if isinstance(value, str) and value in ids:
        return ids[value]
    return value


def _snapshot(tournament) -> list[dict]:
    stages = get_stages(tournament)
    ids = {str(stage.id): f'#{stage.order_no}' for stage in stages}
    return [
        {
            'order_no': stage.order_no,
            'type': stage.type.value,
            'name': stage.name,
            'status': stage.status.value,
            'settings': _normalize(dict(stage.settings or {}), ids),
            'match_count': len(get_matches(tournament, stage)),
        }
        for stage in stages
    ]


@pytest.mark.parametrize('case', sorted(EXPECTED))
def test_template_creates_the_former_stages(
    make_tournament, add_players, manager, case
):
    """A case like `V7-de-double-stop-20`: main stage type, grand final,
    mode of the preliminary round, players.
    """
    _, main, grand_final, mode, players = case.split('-')
    tournament = make_tournament(participant_limit=int(players))
    add_players(tournament, int(players))
    template = get_stage_template(TEMPLATE_KEY)

    with force_locale('de'):
        template.apply(
            StageTemplateRequest(
                party_id=tournament.party_id,
                tournament_id=tournament.id,
                participant_limit=tournament.participant_limit,
                values={
                    'main_stage_size': '8',
                    'main_stage_type': MAIN_STAGE_TYPES[main],
                    'grand_final': grand_final,
                    OPTION_NAME: mode,
                },
                initiator=manager,
            )
        ).unwrap()

    assert _snapshot(tournament) == EXPECTED[case]


def test_offered_but_not_preselected(manager_client, make_tournament):
    tournament = make_tournament(participant_limit=12)

    body = page_text(
        manager_client.get(f'{tournament_path(tournament)}?tab=stages')
    )

    assert f'name="template" value="{TEMPLATE_KEY}"' in body
    assert f'name="template" value="{TEMPLATE_KEY}" checked' not in body
    assert 'K.-o.-Vorrunde + K.-o.' in body


def test_defaults_play_the_round_out_with_a_match_for_third_place(
    manager, make_tournament
):
    tournament = make_tournament(participant_limit=12)
    template = get_stage_template(TEMPLATE_KEY)

    template.apply(
        StageTemplateRequest(
            party_id=tournament.party_id,
            tournament_id=tournament.id,
            participant_limit=tournament.participant_limit,
            values={},
            initiator=manager,
        )
    ).unwrap()

    preliminary, main = get_stages(tournament)
    assert template.default_values(12) == {
        'main_stage_size': '16',
        OPTION_NAME: PLAY_OUT_WITH_THIRD_PLACE,
    }
    assert preliminary.type == StageType.single_elimination
    assert preliminary.settings['play_until_remaining'] is None
    assert preliminary.settings['include_consolation_final'] is True
    assert main.type == StageType.single_elimination


def test_tab_creates_the_stages(manager_client, make_tournament, add_players):
    tournament = make_tournament(participant_limit=12)
    add_players(tournament, 12)

    response = manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={
            'template': TEMPLATE_KEY,
            f'{TEMPLATE_KEY}-main_stage_size': '8',
            f'{TEMPLATE_KEY}-main_stage_type': 'double_elimination',
            f'{TEMPLATE_KEY}-grand_final': 'single',
            f'{TEMPLATE_KEY}-{OPTION_NAME}': STOP,
        },
    )

    assert response.status_code == 302
    preliminary, main = get_stages(tournament)
    assert preliminary.settings['play_until_remaining'] == 8
    assert preliminary.settings['include_consolation_final'] is False
    assert main.type == StageType.double_elimination
    assert main.settings['qualifier_source_stage_ids'] == [str(preliminary.id)]


def test_other_templates_set_nothing_of_it(manager_client, make_tournament):
    tournament = make_tournament(participant_limit=12)

    response = manager_client.post(
        f'{tournament_path(tournament)}/structure',
        data={
            'template': 'swiss_and_knockout',
            'swiss_and_knockout-main_stage_size': '8',
            'swiss_and_knockout-main_stage_type': 'single_elimination',
            'swiss_and_knockout-grand_final': 'single',
            'swiss_and_knockout-swiss_threshold': '3',
        },
    )

    assert response.status_code == 302
    stages = get_stages(tournament)
    assert len(stages) == 2
    for stage in stages:
        assert 'play_until_remaining' not in stage.settings


def test_main_stage_may_take_several_preliminary_rounds_by_hand(
    make_tournament, manager
):
    tournament = make_tournament(participant_limit=32)
    preliminaries = [
        _create_stage(
            tournament,
            manager,
            StageType.single_elimination,
            {'participant_source_mode': 'tournament', **to_settings(STOP, 4)},
        )
        for _ in range(2)
    ]

    main = _create_stage(
        tournament,
        manager,
        StageType.double_elimination,
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(s.id) for s in preliminaries],
            'qualifier_selection_mode': 'per_stage',
            'qualifier_top_n': 4,
        },
    )

    assert main.settings['qualifier_source_stage_ids'] == [
        str(s.id) for s in preliminaries
    ]


def _create_stage(tournament, manager, stage_type, settings):
    return stage_service.create_stage(
        tournament.party_id,
        tournament.id,
        StageDetails(type=stage_type, name=stage_type.value, settings=settings),
        manager,
    ).unwrap()
