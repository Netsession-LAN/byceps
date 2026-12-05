"""
Admin logo libraries: Discord forum images of the notifications
(upload, rename, delete).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import tournament_service
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.notifications import discord_service
from byceps.services.tournament.notifications.models import (
    DiscordConfiguration,
)
from byceps.services.tournament.notifications.logo_discord_forum_images import (
    get_discord_forum_image_assets,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from .logo_library_tests import Library, LogoLibraryTests

from tests.helpers import generate_token


def _use_in_tournament(party_id, admin, url_path: str) -> None:
    tournament = tournament_service.create_tournament(
        party_id,
        f'uses-{generate_token().lower()}',
        admin,
        TournamentFieldValues(
            title='Uses Asset',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    discord_service.configure_discord(
        party_id,
        tournament.id,
        admin,
        DiscordConfiguration(
            enabled=True,
            forum_channel_id='123456789012345678',
            discord_forum_image_url=url_path,
            applied_tag_ids=[],
            event_mask=['tournament_live'],
            discord_dm_enabled=False,
            discord_dm_event_mask=[],
        ),
    ).unwrap()


FORUM_IMAGES = Library(
    'discord-forum',
    'Discord-Forum-Bild',
    lambda _party_id: get_discord_forum_image_assets(),
    'Bild wird von 1 Turnier(en) verwendet',
    _use_in_tournament,
)


@pytest.fixture(scope='module')
def libraries():
    return [FORUM_IMAGES]


@pytest.fixture(params=[FORUM_IMAGES], ids=lambda library: library.segment)
def library(request):
    return request.param


class TestLogoLibrary(LogoLibraryTests):
    """Runs the shared logo library tests with this module's fixtures."""
