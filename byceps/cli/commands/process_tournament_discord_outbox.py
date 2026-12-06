"""
byceps.cli.commands.process_tournament_discord_outbox
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Post the queued tournament events to the Discord forum threads.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import click

from byceps.services.tournament.notifications.discord_service import (
    process_discord_outbox,
)

from .tournament_outbox_worker import (
    OutboxWorker,
    outbox_worker_options,
    run_outbox_worker,
)


@click.command()
@outbox_worker_options
def process_tournament_discord_outbox(limit: int, every: int) -> None:
    run_outbox_worker(
        OutboxWorker(
            process=process_discord_outbox,
            label='Discord',
            name='discord_outbox',
        ),
        limit,
        every,
    )
