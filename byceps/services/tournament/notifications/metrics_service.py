"""
byceps.services.tournament.notifications.metrics_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Metrics of the Discord forum outbox (registered as a metric collector).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.metrics.models import Label, Metric
from byceps.services.tournament.dbmodels import DbTournament

from .dbmodels import DbTournamentDiscordOutbox
from .models import DiscordOutboxStatus


def collect_metrics() -> Iterator[Metric]:
    now = datetime.utcnow()

    yield from _collect_discord_outbox_counts_per_party()
    yield from _collect_discord_queue_lag_per_party(now)


def _collect_discord_outbox_counts_per_party() -> Iterator[Metric]:
    rows = db.session.execute(
        select(
            DbTournament.party_id,
            DbTournamentDiscordOutbox.status,
            db.func.count(DbTournamentDiscordOutbox.id),
        )
        .join(
            DbTournamentDiscordOutbox,
            DbTournament.id == DbTournamentDiscordOutbox.tournament_id,
        )
        .group_by(
            DbTournament.party_id,
            DbTournamentDiscordOutbox.status,
        )
    ).all()

    for party_id, status, count in rows:
        yield Metric(
            'tournament_discord_outbox_count',
            count,
            labels=[Label('party', party_id), Label('status', status)],
        )

    yield from _collect_failed_discord_post_counts_per_party()


def _collect_failed_discord_post_counts_per_party() -> Iterator[Metric]:
    failed_rows = db.session.execute(
        select(
            DbTournament.party_id,
            db.func.count(DbTournamentDiscordOutbox.id),
        )
        .join(
            DbTournamentDiscordOutbox,
            DbTournament.id == DbTournamentDiscordOutbox.tournament_id,
        )
        .filter(
            DbTournamentDiscordOutbox.status.in_(
                [
                    DiscordOutboxStatus.failed.value,
                    DiscordOutboxStatus.dead_letter.value,
                ]
            )
        )
        .group_by(DbTournament.party_id)
    ).all()

    for party_id, count in failed_rows:
        yield Metric(
            'tournament_failed_discord_post_count',
            count,
            labels=[Label('party', party_id)],
        )


def _collect_discord_queue_lag_per_party(now: datetime) -> Iterator[Metric]:
    rows = db.session.execute(
        select(
            DbTournament.party_id,
            db.func.min(DbTournamentDiscordOutbox.created_at),
        )
        .join(
            DbTournamentDiscordOutbox,
            DbTournament.id == DbTournamentDiscordOutbox.tournament_id,
        )
        .filter(
            DbTournamentDiscordOutbox.status.in_(
                [
                    DiscordOutboxStatus.pending.value,
                    DiscordOutboxStatus.failed.value,
                ]
            )
        )
        .group_by(DbTournament.party_id)
    ).all()

    for party_id, oldest_created_at in rows:
        if oldest_created_at is None:
            lag_seconds = 0.0
        else:
            lag_seconds = max(0.0, (now - oldest_created_at).total_seconds())

        yield Metric(
            'tournament_discord_queue_lag_seconds',
            lag_seconds,
            labels=[Label('party', party_id)],
        )
