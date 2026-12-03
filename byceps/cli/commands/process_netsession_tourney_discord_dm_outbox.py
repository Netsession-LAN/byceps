"""
byceps.cli.commands.process_netsession_tourney_discord_dm_outbox
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
"""

import click

from byceps.services.netsession_tourney.discord_dm_outbox import (
    process_discord_dm_outbox,
)

from .netsession_outbox_worker import outbox_worker_options, run_outbox_worker


@click.command()
@outbox_worker_options
def process_netsession_tourney_discord_dm_outbox(
    limit: int, every: int
) -> None:
    run_outbox_worker(
        process_discord_dm_outbox,
        limit,
        every,
        label='Discord-DM',
        name='discord_dm_outbox',
    )
