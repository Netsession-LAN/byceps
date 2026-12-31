"""
State tables, match level: contesting a result in
every match state, report mode and type family, against the target
table `state_match_action_planned` (planned before the routes were
built).

Part 1 contests a report that waits for the confirmation
(`POST …/report/contest`, with the version of the report and a
reason); part 2 contests a completed result (`POST …/result/contest`,
with a reason) with the stage setting "completed results contestable"
switched on.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournamentStage
from byceps.services.tournament.models import MatchState
from byceps.services.tournament.result_contest import (
    COMPLETED_RESULT_CONTESTABLE_SETTING_KEY,
)

from .evidence_recorder import record_matrix_cell
from .permission_requests import Call
from .state_known import assert_state_cell
from .state_known_match import ERROR_TEXTS, RULES
from .state_play_match import reach, write_state
from .state_recipes_match import acting_player, site_url
from .state_requests import StateRequest, observe_request
from .state_targets import UNREACHABLE, load_rows


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]
pytestmark = pytest.mark.tournament_matrix

ROWS = load_rows('state_match_action_planned')
CONTEST_PATHS = {True: '/report/contest', False: '/result/contest'}
CONTEST_REASON = 'The score is wrong'


@pytest.mark.parametrize('row', ROWS, ids=lambda row: row['cell'])
def test_contest_result(permission_env, row):
    state, mode, family = row['state'].split('|')
    bring = write_state if row['expected'] == UNREACHABLE else reach
    world = bring(permission_env, state, mode, family)
    if not _is_part_1(row):
        _allow_contesting_completed_results(world)
    observation = observe_request(
        permission_env, contest_request(world, row, mode), world
    )
    record_matrix_cell(row['cell'])
    assert_state_cell(row, observation, RULES, ERROR_TEXTS)


def contest_request(world, row: dict, mode: str) -> StateRequest:
    """The other side of a waiting report (part 1), or the side that did
    not report the result (part 2): slot 2, but slot 1 where the loser
    reported."""
    part_1 = _is_part_1(row)
    contesting_slot = 1 if mode == 'loser_reports' else 2
    if part_1:
        contesting_slot = 2
    wanted = (
        MatchState.needs_admin_review.value
        if part_1
        else MatchState.disputed.value
    )
    data = {'reason': CONTEST_REASON}
    if part_1:
        match = world.match()
        data['lock_version'] = str(match.lock_version if match else -1)

    def effect(world):
        match = world.match()
        return match.state == wanted and bool(match.dispute_comment)

    return StateRequest(
        app='site',
        user=acting_player(world, contesting_slot),
        call=Call(
            method='POST',
            url=site_url(world, CONTEST_PATHS[part_1]),
            data=data,
        ),
        effect=effect,
    )


def _is_part_1(row: dict) -> bool:
    return 'part 1' in row['action']


def _allow_contesting_completed_results(world) -> None:
    """Switch on part 2 for the stage of the match ("switch on")."""
    match = world.match()
    if match is None:
        return
    db_stage = db.session.get(DbTournamentStage, match.stage_id)
    settings = dict(db_stage.settings_json or {})
    settings[COMPLETED_RESULT_CONTESTABLE_SETTING_KEY] = True
    db_stage.settings_json = settings
    db.session.commit()
