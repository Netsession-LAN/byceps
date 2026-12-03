"""
byceps.cli.commands.process_netsession_tourney_browser_push_outbox
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
"""

import click

from byceps.services.netsession_tourney.browser_push_outbox import (
    process_browser_push_outbox,
)

from .netsession_outbox_worker import (
    OutboxWorker,
    outbox_worker_options,
    run_outbox_worker,
)


@click.command()
@outbox_worker_options
def process_netsession_tourney_browser_push_outbox(
    limit: int, every: int
) -> None:
    run_outbox_worker(
        OutboxWorker(
            process=process_browser_push_outbox,
            label='browser push',
            name='browser_push_outbox',
        ),
        limit,
        every,
    )
