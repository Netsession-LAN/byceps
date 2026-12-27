"""
Crossing, subspace T2a: the engines without a database (see
`crossing_t2a.py`). One test per stage type and setting value runs
every number of participants from 2 to 1,024 and writes each case
into the result book.

Runs only with `-m tournament_crossing`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from .crossing_book import is_resumed_and_done, write_entry
from .crossing_known import Verdicts
from .crossing_known_structure import KNOWN_T2A_DEVIATIONS
from .crossing_t2a import run_case, t2a_groups


def _group_id(cases) -> str:
    first = cases[0]
    settings = '-'.join(f'{k}{v}' for k, v in first['settings']) or 'default'
    return f'{first["type"].value}-{settings}'


@pytest.mark.tournament_crossing
@pytest.mark.parametrize('cases', t2a_groups(), ids=_group_id)
def test_t2a_structure(cases):
    verdicts = Verdicts()
    for case in cases:
        if is_resumed_and_done(case.id):
            continue
        _, violations, structure = run_case(case)
        outcome = verdicts.judge(case, violations, KNOWN_T2A_DEVIATIONS)
        write_entry(case.id, outcome, structure)
    verdicts.conclude(KNOWN_T2A_DEVIATIONS)
