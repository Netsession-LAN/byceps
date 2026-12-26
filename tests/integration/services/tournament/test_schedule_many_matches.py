"""
The schedule loads the new matches of a large league in chunks: one
query takes at most 65,535 parameters.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from uuid import uuid4

from byceps.services.tournament.match_schedule_generated import (
    _get_db_matches_by_round_no,
)


def test_more_match_ids_than_one_query_takes(admin_app):
    # 363 participants of a league play 65,703 matches.
    match_ids = [uuid4() for _ in range(65_703)]

    assert _get_db_matches_by_round_no(match_ids) == {}
