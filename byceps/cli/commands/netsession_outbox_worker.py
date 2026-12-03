"""
byceps.cli.commands.netsession_outbox_worker
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Shared options and run loop of the Netsession outbox worker commands.
"""

from collections.abc import Callable

import click
from dotenv import load_dotenv

from byceps.application import create_worker_app
from byceps.config.integration import (
    read_configuration_from_file_given_in_env_var,
)
from byceps.services.netsession_tourney.worker_loop import repeat_every


def outbox_worker_options(func: Callable) -> Callable:
    """Add the `--limit` and `--every` options of an outbox worker."""
    func = click.option(
        '--every',
        default=0,
        type=int,
        help='Repeat every N seconds in this process (0: run once).',
    )(func)
    return click.option('--limit', default=50, type=int, show_default=True)(
        func
    )


def run_outbox_worker(
    process: Callable[..., int],
    limit: int,
    every: int,
    *,
    label: str,
    name: str,
) -> None:
    """Process the outbox once or every `every` seconds."""
    load_dotenv()

    config = read_configuration_from_file_given_in_env_var()
    app = create_worker_app(config)

    def run() -> None:
        processed = process(limit=limit)
        if processed or not every:
            click.echo(f'processed {processed} {label} outbox item(s)')

    with app.app_context():
        repeat_every(every, run, name=name)
