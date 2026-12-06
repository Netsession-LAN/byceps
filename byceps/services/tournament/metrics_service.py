"""
byceps.services.tournament.metrics_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta

from sqlalchemy import select

from byceps.database import db
from byceps.services.metrics.models import Label, Metric

from .dbmodels import (
    DbTournament,
    DbTournamentApiRequestMetric,
    DbTournamentMatch,
    DbTournamentParticipant,
)
from .models import MatchState


def collect_metrics() -> Iterator[Metric]:
    now = datetime.utcnow()

    yield from _collect_tournament_count_per_party()
    yield from _collect_participant_count_per_party()
    yield from _collect_match_state_counts_per_party()
    yield from _collect_api_error_and_latency_metrics(now)


def _collect_tournament_count_per_party() -> Iterator[Metric]:
    rows = db.session.execute(
        select(
            DbTournament.party_id,
            db.func.count(DbTournament.id),
        ).group_by(DbTournament.party_id)
    ).all()

    for party_id, count in rows:
        yield Metric(
            'tournament_count',
            count,
            labels=[Label('party', party_id)],
        )


def _collect_participant_count_per_party() -> Iterator[Metric]:
    rows = db.session.execute(
        select(
            DbTournament.party_id,
            db.func.count(DbTournamentParticipant.id),
        )
        .join(
            DbTournamentParticipant,
            DbTournament.id == DbTournamentParticipant.tournament_id,
        )
        .group_by(DbTournament.party_id)
    ).all()

    for party_id, count in rows:
        yield Metric(
            'tournament_participant_count',
            count,
            labels=[Label('party', party_id)],
        )


def _collect_match_state_counts_per_party() -> Iterator[Metric]:
    rows = db.session.execute(
        select(
            DbTournament.party_id,
            DbTournamentMatch.state,
            db.func.count(DbTournamentMatch.id),
        )
        .join(
            DbTournamentMatch,
            DbTournament.id == DbTournamentMatch.tournament_id,
        )
        .group_by(
            DbTournament.party_id,
            DbTournamentMatch.state,
        )
    ).all()

    for party_id, state, count in rows:
        labels = [Label('party', party_id), Label('state', state)]
        yield Metric('tournament_match_count', count, labels=labels)

    # Derived signal used as failed result reports indicator.
    failed_rows = db.session.execute(
        select(
            DbTournament.party_id,
            db.func.count(DbTournamentMatch.id),
        )
        .join(
            DbTournamentMatch,
            DbTournament.id == DbTournamentMatch.tournament_id,
        )
        .filter(
            DbTournamentMatch.state.in_(
                [
                    MatchState.needs_admin_review.value,
                    MatchState.disputed.value,
                ]
            )
        )
        .group_by(DbTournament.party_id)
    ).all()

    for party_id, count in failed_rows:
        yield Metric(
            'tournament_failed_result_report_count',
            count,
            labels=[Label('party', party_id)],
        )


def _collect_api_error_and_latency_metrics(now: datetime) -> Iterator[Metric]:
    window_start = now - timedelta(minutes=5)

    yield from _collect_api_error_rate_metrics(window_start)
    yield from _collect_api_latency_metrics(window_start)


def _collect_api_error_rate_metrics(
    window_start: datetime,
) -> Iterator[Metric]:
    totals = db.session.execute(
        select(
            DbTournamentApiRequestMetric.endpoint,
            db.func.count(DbTournamentApiRequestMetric.id),
        )
        .filter(DbTournamentApiRequestMetric.created_at >= window_start)
        .group_by(DbTournamentApiRequestMetric.endpoint)
    ).all()
    totals_by_endpoint = {endpoint: count for endpoint, count in totals}

    errors = db.session.execute(
        select(
            DbTournamentApiRequestMetric.endpoint,
            db.func.count(DbTournamentApiRequestMetric.id),
        )
        .filter(DbTournamentApiRequestMetric.created_at >= window_start)
        .filter(DbTournamentApiRequestMetric.status_code >= 500)
        .group_by(DbTournamentApiRequestMetric.endpoint)
    ).all()
    errors_by_endpoint = {endpoint: count for endpoint, count in errors}

    for endpoint, total_count in totals_by_endpoint.items():
        if total_count <= 0:
            continue
        error_count = errors_by_endpoint.get(endpoint, 0)
        error_rate_percent = (error_count / total_count) * 100.0
        yield Metric(
            'tournament_api_error_rate_percent',
            error_rate_percent,
            labels=[Label('endpoint', endpoint)],
        )


def _collect_api_latency_metrics(window_start: datetime) -> Iterator[Metric]:
    p95_rows = db.session.execute(
        select(
            DbTournamentApiRequestMetric.endpoint,
            db.func.percentile_cont(0.95).within_group(
                DbTournamentApiRequestMetric.duration_ms
            ),
        )
        .filter(DbTournamentApiRequestMetric.created_at >= window_start)
        .group_by(DbTournamentApiRequestMetric.endpoint)
    ).all()

    for endpoint, p95 in p95_rows:
        if p95 is None:
            continue
        yield Metric(
            'tournament_api_latency_p95_ms',
            float(p95),
            labels=[Label('endpoint', endpoint)],
        )
