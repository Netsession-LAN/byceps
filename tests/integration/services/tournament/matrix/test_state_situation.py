"""
State tables, table "tournament situation × action": every
action and variant in each of the eleven situations of a tournament,
against the target table (`state_situation_action.csv`).

Runs with the full matrix (`-m tournament_matrix`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .evidence_recorder import record_matrix_cell
from .state_known import assert_state_cell
from .state_known_situation import ERROR_TEXTS, KNOWN_SITUATION_DEVIATIONS
from .state_recipes_situation import observe_cell
from .state_recipes_situation_admin import TOURNAMENT_RECIPES
from .state_recipes_situation_answers import ANSWER_RECIPES
from .state_recipes_situation_flatout2 import FLATOUT2_RECIPES
from .state_recipes_situation_matches import MATCH_RECIPES
from .state_recipes_situation_participants import PARTICIPANT_RECIPES
from .state_recipes_situation_site import SITE_RECIPES
from .state_recipes_situation_stages import STAGE_RECIPES
from .state_targets import load_rows


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]

ROWS = load_rows('state_situation_action')
RECIPES = {
    **TOURNAMENT_RECIPES,
    **PARTICIPANT_RECIPES,
    **STAGE_RECIPES,
    **MATCH_RECIPES,
    **FLATOUT2_RECIPES,
    **SITE_RECIPES,
    **ANSWER_RECIPES,
}


def test_every_variant_has_a_recipe():
    variants = {(row['action'], row['variant']) for row in ROWS}
    assert variants == set(RECIPES)


@pytest.mark.tournament_matrix
@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['cell'])
def test_situation_action(permission_env, row):
    observation = observe_cell(permission_env, row, RECIPES)
    record_matrix_cell(row['cell'])
    assert_state_cell(row, observation, KNOWN_SITUATION_DEVIATIONS, ERROR_TEXTS)
