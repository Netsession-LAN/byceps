"""
byceps.cli.commands.run_tournament_discord_bot
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
"""

from __future__ import annotations

import asyncio

import click
import discord
from dotenv import load_dotenv
from flask_babel import force_locale

from byceps.application import create_worker_app
from byceps.config.integration import (
    read_configuration_from_file_given_in_env_var,
)
from byceps.services.tournament.notifications.discord_dm_service import (
    get_configured_discord_bot_credentials,
)
from byceps.util.l10n import get_default_locale
from byceps.util.result import Err, Ok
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
    """Start the Discord gateway bot of the tournament notifications."""
    load_dotenv()

    configure_sentry_from_env('worker')

    config = read_configuration_from_file_given_in_env_var()
    app = create_worker_app(config)

    with app.app_context(), force_locale(get_default_locale()):
        match get_configured_discord_bot_credentials():
            case Ok(None):
                click.echo(
                    'No configured Discord bot credentials found. '
                    'Nothing to connect.'
                )
                return
            case Ok((_, bot_token)):
                token = bot_token
            case Err(message):
                raise click.ClickException(message)

    intents = discord.Intents.none()
    intents.guilds = True

    client = TournamentDiscordClient(intents=intents)
    asyncio.run(client.start(token))
