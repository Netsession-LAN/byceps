"""
Requests that fail must not each write a metric row (anybody could fill
the table with garbage requests).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import delete, func, select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentApiRequestMetric,
)


def _metric_count() -> int:
    return db.session.scalar(
        select(func.count()).select_from(DbTournamentApiRequestMetric)
    )


def test_failing_requests_write_no_metric(api_client, read_headers, party):
    db.session.execute(delete(DbTournamentApiRequestMetric))
    db.session.commit()
    base = 'http://api.ns.test/v1/tournaments/tournaments'

    assert api_client.get(f'{base}?party_id={party.id}').status_code == 401
    assert api_client.get(base, headers=read_headers).status_code == 400
    assert (
        api_client.get(
            base + '?party_id=no-such-party', headers=read_headers
        ).status_code
        == 404
    )
    assert _metric_count() == 0

    assert (
        api_client.get(
            f'{base}?party_id={party.id}', headers=read_headers
        ).status_code
        == 200
    )
    assert _metric_count() == 1
