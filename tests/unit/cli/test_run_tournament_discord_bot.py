"""
The Discord bot command starts a client per configured bot.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from click.testing import CliRunner
import pytest

from byceps.cli.commands import run_tournament_discord_bot as bot_command


@pytest.fixture
def started(monkeypatch):
    """Replace the connection to Discord; record the started bots."""
    started_tokens = []

    async def start(self, bot_token):
        started_tokens.append(bot_token)
        if bot_token == 'broken':
            raise RuntimeError('login failed')

    monkeypatch.setattr(bot_command.TournamentDiscordClient, 'start', start)
    return started_tokens


def _run(monkeypatch, bot_tokens):
    monkeypatch.setattr(
        bot_command, '_load_discord_bot_tokens', lambda: set(bot_tokens)
    )
    return CliRunner().invoke(bot_command.run_tournament_discord_bot)


def test_without_bot_nothing_is_started(monkeypatch, started):
    result = _run(monkeypatch, [])

    assert result.exit_code == 0
    assert 'Nothing to connect.' in result.output
    assert started == []


def test_one_bot_is_started(monkeypatch, started):
    result = _run(monkeypatch, ['token-a'])

    assert result.exit_code == 0
    assert started == ['token-a']


def test_a_client_is_started_per_bot(monkeypatch, started):
    result = _run(monkeypatch, ['token-b', 'token-a'])

    assert result.exit_code == 0
    assert started == ['token-a', 'token-b']


def test_a_failing_bot_does_not_stop_the_others(monkeypatch, started):
    result = _run(monkeypatch, ['broken', 'token-a'])

    assert result.exit_code == 0
    assert started == ['broken', 'token-a']
    assert 'Discord bot #1 stopped: RuntimeError' in result.output
    assert 'broken' not in result.output
