"""
The stage templates create the same stages as the former stage builder
wizard (and, for the formats that were only available by hand, the
stage form).

`data/stage_template_snapshots.json` holds what the former ways stored
for every case (recorded once with them): the stages in order with type,
name, status, settings (stage IDs replaced by `#<order number>`) and the
number of matches, and the error messages, if any.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import json
from pathlib import Path

from flask_babel import force_locale
import pytest

from byceps.services.tournament.engines.registry import get_stage_type_spec
from byceps.services.tournament.models import RegistrationMode, TournamentMode
from byceps.services.tournament.stage_pairs import is_stage_pair_allowed
from byceps.services.tournament.stage_sources import get_source_stage_ids
from byceps.services.tournament.stage_template_models import (
    StageTemplateRequest,
)
from byceps.services.tournament.stage_templates import get_stage_template

from tests.integration.blueprints.admin.tournament import stage_fixtures
from tests.integration.blueprints.admin.tournament.stage_fixtures import (
    get_matches,
    get_stages,
)


add_players = stage_fixtures.add_players
make_tournament = stage_fixtures.make_tournament
manager = stage_fixtures.manager
ticket_category = stage_fixtures.ticket_category
tourney_app = stage_fixtures.tourney_app

EXPECTED = json.loads(
    (
        Path(__file__).parent / 'data' / 'stage_template_snapshots.json'
    ).read_text(encoding='utf-8')
)

# Ready players of the solo FFA tournaments (the FFA stage builder plans
# with the ready participants).
FFA_PLAYERS = 20
FFA_POINTS = '1: 10\n2: 6\n3: 4\n4: 2'

# The formats that were only available by hand got their stage name from
# the admin; the template names the stage itself.
EXPECTED_DIFFERENCES = {
    'V5': {'name'},
    'V6': {'name'},
    'F1': {'name'},
}

TEMPLATE_KEYS = {
    'V1': 'single_elimination',
    'V2': 'double_elimination',
    'V3': 'groups_and_knockout',
    'V4': 'swiss_and_knockout',
    'V5': 'league',
    'V6': 'swiss',
    'F1': 'ffa_points',
    'F2': 'ffa_knockout',
    'F3': 'ffa_preliminary_and_final',
    'F4': 'flatout2',
}


def _values(case: str) -> dict:
    """Return the template values of a case like `V3-solo-16-de-double`."""
    kind, _registration, *rest = case.split('-')
    values: dict = {}
    if rest:
        values['main_stage_size'] = rest[0]
    if kind == 'V2':
        values['grand_final'] = rest[1]
    if kind in {'V3', 'V4'}:
        values['main_stage_type'] = {
            'se': 'single_elimination',
            'de': 'double_elimination',
        }[rest[1]]
        values['grand_final'] = rest[2]
    if kind == 'V3' and rest[-1] == 'groups4':
        values['round_robin_group_count'] = 4
    if kind in {'V4', 'V6'}:
        values['swiss_threshold'] = 3
    if kind in {'F2', 'F3', 'F4'}:
        values['max_players_per_match'] = int(rest[1])
    if kind == 'F4':
        values['use_preliminary'] = rest[2] == 'pre'
    if kind == 'F1':
        values['placement_points'] = FFA_POINTS
    return values


def _normalize(value, ids):
    if isinstance(value, dict):
        return {key: _normalize(item, ids) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize(item, ids) for item in value]
    if isinstance(value, str) and value in ids:
        return ids[value]
    return value


def _snapshot(tournament, ignored: set[str]) -> list[dict]:
    stages = get_stages(tournament)
    ids = {str(stage.id): f'#{stage.order_no}' for stage in stages}
    snapshot = [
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
    return [_without(stage, ignored) for stage in snapshot]


def _without(stage: dict, ignored: set[str]) -> dict:
    return {key: value for key, value in stage.items() if key not in ignored}


def _make(make_tournament, add_players, case: str):
    kind, registration = case.split('-')[:2]
    mode = TournamentMode.ffa if kind.startswith('F') else TournamentMode.duel
    kwargs = {}
    if registration == 'team':
        kwargs = {
            'registration_mode': RegistrationMode.team,
            'team_size': 2,
            'substitute_count': 0,
        }
    tournament = make_tournament(mode, **kwargs)
    if mode == TournamentMode.ffa and registration == 'solo':
        add_players(tournament, FFA_PLAYERS)
    return tournament


@pytest.mark.parametrize('case', sorted(EXPECTED))
def test_template_creates_the_former_stages(
    tourney_app, make_tournament, add_players, manager, case
):
    kind = case.split('-')[0]
    tournament = _make(make_tournament, add_players, case)
    template = get_stage_template(TEMPLATE_KEYS[kind])

    with force_locale('de'):
        result = template.apply(
            StageTemplateRequest(
                party_id=tournament.party_id,
                tournament_id=tournament.id,
                participant_limit=tournament.participant_limit,
                values=_values(case),
                initiator=manager,
            )
        )

    expected = EXPECTED[case]
    ignored = EXPECTED_DIFFERENCES.get(kind, set())
    errors = [result.unwrap_err()] if result.is_err() else []
    assert errors == expected['errors']
    assert _snapshot(tournament, ignored) == [
        _without(stage, ignored) for stage in expected['stages']
    ]


@pytest.mark.parametrize('case', sorted(EXPECTED))
def test_template_uses_no_by_hand_only_pair(
    tourney_app, make_tournament, add_players, manager, case
):
    kind = case.split('-')[0]
    tournament = _make(make_tournament, add_players, case)
    template = get_stage_template(TEMPLATE_KEYS[kind])

    with force_locale('de'):
        template.apply(
            StageTemplateRequest(
                party_id=tournament.party_id,
                tournament_id=tournament.id,
                participant_limit=tournament.participant_limit,
                values=_values(case),
                initiator=manager,
            )
        )

    assert _refused_pairs(get_stages(tournament)) == []


def _refused_pairs(stages) -> list[tuple]:
    types_by_id = {stage.id: stage.type for stage in stages}
    refused = []
    for stage in stages:
        family = get_stage_type_spec(stage.type).family
        source_types = {
            types_by_id[source_id]
            for source_id in get_source_stage_ids(stage.settings or {})
        }
        refused.extend(
            (source_type, stage.type)
            for source_type in source_types
            if not is_stage_pair_allowed(family, source_type, stage.type)
        )
    return refused


def test_snapshot_covers_every_core_template():
    kinds = {case.split('-')[0] for case in EXPECTED}

    assert {TEMPLATE_KEYS[kind] for kind in kinds} == set(
        TEMPLATE_KEYS.values()
    )
