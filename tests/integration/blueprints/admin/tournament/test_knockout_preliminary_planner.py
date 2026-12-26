"""
Admin: the stage builder offers a knockout preliminary round, but does
not choose it; chosen, it is played out (with a match for 3rd place by
default) or stopped as soon as as many are left as advance.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import re

import pytest

from byceps.services.tournament.blueprints.admin.route_config import (
    STAGE_BUILDER_WIZARD_SESSION_KEY,
)
from byceps.services.tournament.knockout_preliminary.planner_option import (
    OPTION_NAME,
    PLAY_OUT,
    PLAY_OUT_WITH_THIRD_PLACE,
    STOP,
)
from byceps.services.tournament.models import StageType

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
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


def is_selected(body: str, value: str) -> bool:
    """Tell if the option with the value is selected in the HTML."""
    value = re.escape(value)
    return bool(
        re.search(rf'<option selected value="{value}"', body)
        or re.search(rf'<option value="{value}" selected', body)
    )


def _builder_url(tournament, step):
    return f'{tournament_path(tournament)}/stages/builder/{step}'


def _wizard_state(client, tournament) -> dict:
    with client.session_transaction() as session:
        return session[STAGE_BUILDER_WIZARD_SESSION_KEY][
            str(tournament.party_id)
        ][str(tournament.id)]


def _post_main(client, tournament, main_type='single_elimination'):
    response = client.post(
        _builder_url(tournament, 'main'),
        data={
            'generation_basis': 'ready',
            'main_stage_type': main_type,
            'main_stage_size': '8',
            'grand_final': 'single',
        },
    )
    assert response.headers['Location'].endswith('/preliminary')


def _post_preliminary(client, tournament, **data):
    response = client.post(
        _builder_url(tournament, 'preliminary'),
        data={'swiss_threshold': '3', **data},
    )
    assert response.headers['Location'].endswith('/timing')
    response = client.post(_builder_url(tournament, 'timing'), data={})
    assert response.headers['Location'].endswith('/review')


def test_offered_but_not_chosen(manager_client, make_tournament):
    tournament = make_tournament(participant_limit=12)
    _post_main(manager_client, tournament)

    body = page_text(
        manager_client.get(_builder_url(tournament, 'preliminary'))
    )

    assert '<option value="single_elimination">Single Elimination' in body
    assert not is_selected(body, 'single_elimination')
    assert _wizard_state(manager_client, tournament).get('use_preliminary') in (
        None,
        False,
    )
    assert 'data-preliminary-option-for="single_elimination"' in body
    assert 'K.-o.-Vorrunde' in body
    assert is_selected(body, PLAY_OUT_WITH_THIRD_PLACE)


def test_without_the_choice_the_plan_is_as_before(
    manager_client, make_tournament, add_players
):
    tournament = make_tournament(participant_limit=12)
    add_players(tournament, 12)
    _post_main(manager_client, tournament)

    _post_preliminary(
        manager_client,
        tournament,
        use_preliminary='y',
        preliminary_type='swiss',
        **{OPTION_NAME: STOP},
    )

    assert (
        _wizard_state(manager_client, tournament)['preliminary_options'] == {}
    )
    manager_client.post(_builder_url(tournament, 'review'))
    for stage in get_stages(tournament):
        assert 'play_until_remaining' not in stage.settings


@pytest.mark.parametrize(
    ('main_type', 'mode', 'remaining', 'third_place', 'review_line'),
    [
        (
            'single_elimination',
            STOP,
            8,
            False,
            (
                'K.-o.-Vorrunde: 4 Matches, sie endet, sobald 8 übrig sind; '
                'diese kommen weiter.'
            ),
        ),
        (
            'double_elimination',
            PLAY_OUT_WITH_THIRD_PLACE,
            None,
            True,
            (
                'K.-o.-Vorrunde: 12 Matches, ausgespielt; die besten 8 nach '
                'erreichter Runde kommen weiter.'
            ),
        ),
        (
            'single_elimination',
            PLAY_OUT,
            None,
            False,
            'K.-o.-Vorrunde: 11 Matches, ausgespielt',
        ),
    ],
)
def test_chosen_round_is_planned(
    manager_client,
    make_tournament,
    add_players,
    main_type,
    mode,
    remaining,
    third_place,
    review_line,
):
    tournament = make_tournament(participant_limit=12)
    add_players(tournament, 12)
    _post_main(manager_client, tournament, main_type)
    _post_preliminary(
        manager_client,
        tournament,
        use_preliminary='y',
        preliminary_type='single_elimination',
        **{OPTION_NAME: mode},
    )

    review = page_text(manager_client.get(_builder_url(tournament, 'review')))
    assert review_line in review

    manager_client.post(_builder_url(tournament, 'review'))
    stages = get_stages(tournament)
    preliminary = next(
        s for s in stages if s.settings['builder_role'] == 'preliminary'
    )
    main = next(s for s in stages if s.settings['builder_role'] == 'main')
    assert preliminary.type == StageType.single_elimination
    assert preliminary.settings['play_until_remaining'] == remaining
    assert preliminary.settings['include_consolation_final'] is third_place
    assert main.type == StageType(main_type)
    assert main.settings['participant_source_mode'] == 'stage_qualifiers'
    assert main.settings['qualifier_source_stage_ids'] == [str(preliminary.id)]
