"""
The outbox worker commands share options and run loop.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from contextlib import nullcontext
from types import SimpleNamespace

from click.testing import CliRunner
import pytest

from byceps.cli.commands import (
    tournament_outbox_worker,
    process_tournament_browser_push_outbox as push_command,
    process_tournament_discord_dm_outbox as dm_command,
    process_tournament_discord_outbox as forum_command,
)


@pytest.fixture
def worker_env(monkeypatch):
    calls = {'repeat': []}
    monkeypatch.setattr(tournament_outbox_worker, 'load_dotenv', lambda: None)
    monkeypatch.setattr(
        tournament_outbox_worker,
        'read_configuration_from_file_given_in_env_var',
        lambda: 'config',
    )
    monkeypatch.setattr(
        tournament_outbox_worker,
        'create_worker_app',
        lambda config: SimpleNamespace(app_context=nullcontext),
    )

    def fake_repeat_every(every, run, *, name):
        calls['repeat'].append((every, name))
        run()

    monkeypatch.setattr(
        tournament_outbox_worker, 'repeat_every', fake_repeat_every
    )
    return calls


@pytest.mark.parametrize(
    ('module', 'command_name', 'process_name', 'label', 'loop_name'),
    [
        (
            push_command,
            'process_tournament_browser_push_outbox',
            'process_browser_push_outbox',
            'browser push',
            'browser_push_outbox',
        ),
        (
            dm_command,
            'process_tournament_discord_dm_outbox',
            'process_discord_dm_outbox',
            'Discord-DM',
            'discord_dm_outbox',
        ),
        (
            forum_command,
            'process_tournament_discord_outbox',
            'process_discord_outbox',
            'Discord',
            'discord_outbox',
        ),
    ],
)
def test_command_processes_its_outbox(
    worker_env,
    monkeypatch,
    module,
    command_name,
    process_name,
    label,
    loop_name,
):
    limits = []

    def fake_process(*, limit):
        limits.append(limit)
        return 3

    monkeypatch.setattr(module, process_name, fake_process)
    command = getattr(module, command_name)

    result = CliRunner().invoke(command, ['--limit', '7', '--every', '0'])

    assert result.exit_code == 0, result.output
    assert limits == [7]
    assert result.output == f'processed 3 {label} outbox item(s)\n'
    assert worker_env['repeat'] == [(0, loop_name)]


def test_defaults_and_quiet_repeat(worker_env, monkeypatch):
    monkeypatch.setattr(
        push_command, 'process_browser_push_outbox', lambda *, limit: 0
    )

    result = CliRunner().invoke(
        push_command.process_tournament_browser_push_outbox,
        ['--every', '5'],
    )

    # Repeating with nothing processed stays quiet.
    assert result.exit_code == 0
    assert result.output == ''
    assert worker_env['repeat'] == [(5, 'browser_push_outbox')]
