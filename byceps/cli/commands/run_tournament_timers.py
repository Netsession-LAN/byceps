"""
byceps.cli.commands.run_tournament_timers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Run the time-driven tasks of the tournament system.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import click
from dotenv import load_dotenv

from byceps.application import create_worker_app
from byceps.config.integration import (
    read_configuration_from_file_given_in_env_var,
)
from byceps.services.tournament.timers import get_timer_tasks, run_timer_tasks
from byceps.services.tournament.worker_loop import repeat_every


@click.command()
@click.option(
    '--every',
    default=0,
    type=int,
    help='Repeat every N seconds in this process (0: run once).',
)
def run_tournament_timers(every: int) -> None:
    load_dotenv()

    config = read_configuration_from_file_given_in_env_var()
    app = create_worker_app(config)

    with app.app_context():
        repeat_every(every, _run, name='tournament_timers')


def _run() -> None:
    for message in run_timer_tasks(get_timer_tasks()):
        click.echo(message)
