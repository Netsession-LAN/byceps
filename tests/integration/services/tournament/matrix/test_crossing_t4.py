"""
Crossing, subspace T4: every case plays a tournament through, closes it,
checks the invariants 0–8 and the order of the ranking, and then
visits the pages of the site for its format (see `crossing_t4.py`,
`crossing_t4_checks.py`). Each case is written into the result book.

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import os

import pytest

from .crossing_book import is_resumed_and_done, write_entry
from .crossing_judge import conclude, judge_record
from .crossing_known_lifecycle import KNOWN_T4_DEVIATIONS
from .crossing_t4 import HEAVY_VARIABLE, is_heavy, lifecycle_case, t4_cases
from .crossing_t4_checks import (
    page_violations,
    ranking_violations,
    site_showing,
    too_few_to_play,
    without_small_field_refusals,
)
from .fingerprint import normalized_state
from .invariants import INVARIANTS
from .lifecycle import run_lifecycle


pytest_plugins = [
    'tests.integration.services.tournament.matrix.permission_fixtures'
]


@pytest.mark.tournament_crossing
@pytest.mark.parametrize('case', t4_cases(), ids=lambda case: case.id)
def test_t4_play_through(matrix_env, fast_users, permission_apps, site, case):
    if is_resumed_and_done(case.id):
        pytest.skip('already in the result book')
    heavy = os.environ.get(HEAVY_VARIABLE)
    if heavy and (heavy == 'only') != is_heavy(case):
        pytest.skip(f'{HEAVY_VARIABLE}={heavy}')
    record = run_lifecycle(lifecycle_case(case), matrix_env)
    if too_few_to_play(record):
        reason = 'not applicable: fewer than two entrants left'
        write_entry(case.id, reason, normalized_state(record))
        pytest.skip(reason)
    violations = {name: check(record) for name, check in INVARIANTS.items()}
    violations['inv0_lifecycle'] = without_small_field_refusals(
        record, violations['inv0_lifecycle']
    )
    violations['t4_ranking'] = ranking_violations(record)
    with site_showing(site.id, record.tournament.party_id):
        client = permission_apps['site'].test_client()
        violations['t4_pages'] = page_violations(client, record)
    outcome, problems, findings = judge_record(
        record, violations, KNOWN_T4_DEVIATIONS
    )
    write_entry(case.id, outcome, normalized_state(record))
    conclude(case.id, problems, findings)
