"""
The timer command runs the tournament timer tasks in a worker app.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from contextlib import nullcontext
from types import SimpleNamespace

from click.testing import CliRunner

from byceps.cli.commands import run_tournament_timers as command
from byceps.services.tournament.timers import TimerTask


def test_runs_tasks_and_prints_messages(monkeypatch):
    loops = []
    monkeypatch.setattr(command, 'load_dotenv', lambda: None)
    monkeypatch.setattr(
        command,
        'read_configuration_from_file_given_in_env_var',
        lambda: 'config',
    )
    monkeypatch.setattr(
        command,
        'create_worker_app',
        lambda config: SimpleNamespace(app_context=nullcontext),
    )
    monkeypatch.setattr(
        command,
        'get_timer_tasks',
        lambda: [TimerTask(run=lambda: 4, message='handled {count}')],
    )

    def fake_repeat_every(every, run, *, name):
        loops.append((every, name))
        run()

    monkeypatch.setattr(command, 'repeat_every', fake_repeat_every)

    result = CliRunner().invoke(
        command.run_tournament_timers, ['--every', '60']
    )

    assert result.exit_code == 0, result.output
    assert result.output == 'handled 4\n'
    assert loops == [(60, 'tournament_timers')]
