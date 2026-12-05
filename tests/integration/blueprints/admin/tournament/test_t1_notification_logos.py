"""Admin logo libraries: Discord forum images of the notifications
(upload, rename, delete).
"""

import pytest

from byceps.services.tournament import tournament_service
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.notifications import discord_service
from byceps.services.tournament.notifications.logo_discord_forum_images import (
    get_discord_forum_image_assets,
)

from .t1_logo_library_tests import *  # noqa: F403 (the shared tests)
from .t1_logo_library_tests import Library

from tests.helpers import generate_token


def _use_in_tournament(party_id, admin, url_path: str) -> None:
    tournament = tournament_service.create_tournament(
        party_id,
        f't1-uses-{generate_token().lower()}',
        'T1 Uses Asset',
        TournamentMode.duel,
        RegistrationMode.solo,
        admin,
    ).unwrap()
    discord_service.configure_discord(
        party_id,
        tournament.id,
        admin,
        enabled=True,
        forum_channel_id='123456789012345678',
        discord_forum_image_url=url_path,
        applied_tag_ids=[],
        event_mask=['tournament_live'],
        discord_dm_enabled=False,
        discord_dm_event_mask=[],
    ).unwrap()


FORUM_IMAGES = Library(
    'discord-forum',
    'Discord-Forum-Bild',
    get_discord_forum_image_assets,
    'Bild wird von 1 Turnier(en) verwendet',
    _use_in_tournament,
)


@pytest.fixture(scope='module')
def libraries():
    return [FORUM_IMAGES]


@pytest.fixture(params=[FORUM_IMAGES], ids=lambda library: library.segment)
def library(request):
    return request.param
