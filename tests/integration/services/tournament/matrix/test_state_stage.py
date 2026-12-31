"""
State tables, stage level: every stage action in a draft
and a live tournament with the stage in every status and with every
content, the preconditions of drawing and resetting, and the
transitions of the system, against the target table
`state_stage_action` (`state_targets.py`).

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournament

from .evidence_recorder import record_matrix_cell
from .state_known import assert_state_cell
from .state_known_stage import ERROR_TEXTS, KNOWN_DEVIATIONS
from .state_recipes_stage import (
    build_stage_cell,
    db_stage,
    generation_data,
    match_ids,
    observe_page_request,
    stage_request,
    stage_status,
)
from .state_recipes_stage_special import observe_special
from .state_targets import load_rows


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ROWS = load_rows('state_stage_action')
MATRIX_VARIANTS = ('tournament draft', 'tournament live')


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['cell'])
def test_stage_action(permission_env, make_user, make_ticket_category, row):
    if row['variant'].split(',')[0] in MATRIX_VARIANTS:
        observation = _observe(permission_env, row)
    else:
        makers = (make_user, make_ticket_category)
        observation = observe_special(permission_env, makers, row)
    record_matrix_cell(row['cell'])
    assert_state_cell(row, observation, KNOWN_DEVIATIONS, ERROR_TEXTS)


def _observe(env, row: dict):
    cell = build_stage_cell(env, row)
    action = row['action'].removeprefix('admin.')
    request = _ACTIONS[action](env, cell)
    return observe_page_request(env, request, cell.world)


def _ids(cell) -> tuple:
    return cell.world.party.id, cell.tournament.id, cell.stage_id


# --- the actions ------------------------------------------------------------------


def _update(env, cell):
    name = 'Renamed stage'
    data = {'type': 'single_elimination', 'name': name}

    def effect(world):
        return db_stage(cell.stage_id).name == name

    return stage_request(env, _ids(cell), '/update', data, effect)


def _source_update(env, cell):
    data = {'participant_source_mode': 'tournament'}

    def effect(world):
        settings = db_stage(cell.stage_id).settings_json or {}
        return settings.get('participant_source_mode') == 'tournament'

    return stage_request(env, _ids(cell), '/participant-source', data, effect)


def _delete(env, cell):
    def effect(world):
        return db_stage(cell.stage_id) is None

    return stage_request(env, _ids(cell), '/delete', effect=effect)


def _generate(env, cell):
    before = match_ids(cell.stage_id)
    data = generation_data(cell.world.party, cell.tournament, cell.stage_id)

    def effect(world):
        after = match_ids(cell.stage_id)
        renewed = not before or not (after & before)
        return (
            bool(after)
            and renewed
            and stage_status(cell.stage_id)
            == (_status_after_drawing(cell.tournament.id))
        )

    return stage_request(env, _ids(cell), '/generate', data, effect)


def _status_after_drawing(tournament_id) -> str:
    """A drawn stage goes live with a live tournament; in a draft it
    stays a draft (formats.rst:341-343)."""
    db.session.expire_all()
    status = db.session.get(DbTournament, tournament_id).status
    return 'live' if status == 'live' else 'draft'


def _reset(env, cell):
    def effect(world):
        empty = not match_ids(cell.stage_id)
        return empty and stage_status(cell.stage_id) == 'draft'

    return stage_request(env, _ids(cell), '/reset', effect=effect)


_ACTIONS = {
    'stage_update': _update,
    'stage_participant_source_update': _source_update,
    'stage_delete': _delete,
    'stage_generate': _generate,
    'stage_reset': _reset,
}
