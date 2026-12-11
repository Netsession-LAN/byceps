"""
byceps.cli.commands.process_tournament_discord_dm_outbox
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import click

from byceps.services.tournament.notifications.discord_dm_outbox import (
    process_discord_dm_outbox,
)

from .tournament_outbox_worker import (
    OutboxWorker,
    outbox_worker_options,
    run_outbox_worker,
)


@click.command()
@outbox_worker_options
def process_tournament_discord_dm_outbox(limit: int, every: int) -> None:
    run_outbox_worker(
        OutboxWorker(
            process=process_discord_dm_outbox,
            label='Discord-DM',
            name='discord_dm_outbox',
        ),
        limit,
        every,
    )
