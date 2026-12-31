"""
byceps.cli.commands.run_tournament_discord_bot
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable

import click
import discord
from dotenv import load_dotenv
from flask_babel import force_locale

from byceps.application import create_worker_app
from byceps.config.integration import (
    read_configuration_from_file_given_in_env_var,
)
from byceps.services.tournament.notifications.discord_dm_service import (
    get_configured_discord_bot_tokens,
)
from byceps.util.l10n import get_default_locale
from byceps.util.sentry import configure_sentry_from_env


class TournamentDiscordClient(discord.Client):
    async def on_ready(self) -> None:
        await self.change_presence(
            status=discord.Status.online,
            activity=discord.Game(name='BYCEPS'),
        )
        click.echo(f'Connected to Discord as {self.user}.')


@click.command()
def run_tournament_discord_bot() -> None:
    """Start the Discord gateway bots of the tournament notifications,
    one per configured bot token."""
    bot_tokens = _load_discord_bot_tokens()
    if not bot_tokens:
        click.echo(
            'No configured Discord bot credentials found. Nothing to connect.'
        )
        return

    asyncio.run(_run_discord_clients(sorted(bot_tokens)))


def _load_discord_bot_tokens() -> set[str]:
    load_dotenv()

    configure_sentry_from_env('worker')

    config = read_configuration_from_file_given_in_env_var()
    app = create_worker_app(config)

    with app.app_context(), force_locale(get_default_locale()):
        return get_configured_discord_bot_tokens()


async def _run_discord_clients(bot_tokens: Iterable[str]) -> None:
    """Run a client per bot; a client that fails does not stop the others."""
    await asyncio.gather(
        *(
            _run_discord_client(number, bot_token)
            for number, bot_token in enumerate(bot_tokens, start=1)
        )
    )


async def _run_discord_client(number: int, bot_token: str) -> None:
    intents = discord.Intents.none()
    intents.guilds = True

    try:
        async with TournamentDiscordClient(intents=intents) as client:
            await client.start(bot_token)
    except Exception as exc:
        click.echo(
            f'Discord bot #{number} stopped: {type(exc).__name__}', err=True
        )
