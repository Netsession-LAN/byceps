"""
byceps.cli.commands.tournament_outbox_worker
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Shared options and run loop of the tournament outbox worker commands.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections.abc import Callable
from dataclasses import dataclass

import click
from dotenv import load_dotenv

from byceps.application import create_worker_app
from byceps.config.integration import (
    read_configuration_from_file_given_in_env_var,
)
from byceps.services.tournament.worker_loop import repeat_every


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


@dataclass(frozen=True, kw_only=True)
class OutboxWorker:
    process: Callable[..., int]
    label: str  # in the output: "processed 3 <label> outbox item(s)"
    name: str  # of the repeat loop


def run_outbox_worker(worker: OutboxWorker, limit: int, every: int) -> None:
    """Process the outbox once or every `every` seconds."""
    load_dotenv()

    config = read_configuration_from_file_given_in_env_var()
    app = create_worker_app(config)

    def run() -> None:
        processed = worker.process(limit=limit)
        if processed or not every:
            click.echo(f'processed {processed} {worker.label} outbox item(s)')

    with app.app_context():
        repeat_every(every, run, name=worker.name)
