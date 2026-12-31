"""
Discord IDs (snowflakes: 17-20 digits) are checked when configured, not
only later when sending fails.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.database import db
from byceps.services.tournament import tournament_service
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
)
from byceps.services.tournament.notifications import (
    discord_dm_service,
    discord_service,
)
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentDiscordDmConfig,
)
from byceps.services.tournament.notifications.models import (
    DiscordConfiguration,
    DiscordDmConfigUpdate,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token


@pytest.mark.parametrize(
    ('channel_id', 'accepted'),
    [('123456789012345678', True), ('abc', False), ('12345', False)],
)
def test_forum_channel_id_must_be_a_discord_id(
    admin_app, party, admin_user, channel_id, accepted
):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-discord-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Discord',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()

    result = discord_service.configure_discord(
        party.id,
        tournament.id,
        admin_user,
        DiscordConfiguration(
            enabled=False,
            forum_channel_id=channel_id,
            discord_forum_image_url=None,
            applied_tag_ids=[],
            event_mask=[],
            discord_dm_enabled=False,
            discord_dm_event_mask=[],
        ),
    )

    assert result.is_ok() == accepted


@pytest.mark.parametrize(
    ('application_id', 'accepted'),
    [('123456789012345678', True), ('my-bot', False)],
)
def test_dm_application_id_must_be_a_discord_id(
    admin_app, party, application_id, accepted
):
    result = discord_dm_service.configure_discord_dm(
        party.id,
        DiscordDmConfigUpdate(
            enabled=False,
            application_id=application_id,
            bot_token=None,
            default_event_mask=[],
        ),
    )

    assert result.is_ok() == accepted


def test_rejected_dm_config_without_bot_token_is_not_stored(
    admin_app, make_party, brand
):
    """A new config without bot token used to stay in the database
    session after being rejected, so a later commit stored it."""
    party = make_party(brand)
    result = discord_dm_service.configure_discord_dm(
        party.id,
        DiscordDmConfigUpdate(
            enabled=True,
            application_id='123456789012345678',
            bot_token=None,
            default_event_mask=[],
        ),
    )
    assert result.is_err()

    db.session.commit()

    assert db.session.get(DbTournamentDiscordDmConfig, party.id) is None
