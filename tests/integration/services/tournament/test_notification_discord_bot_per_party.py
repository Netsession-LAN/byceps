"""
Each party posts to the Discord forum with its own bot, so that
several parties with different bots do not get in each other's way.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

import httpx
import respx

from byceps.database import db
from byceps.services.tournament import tournament_service
from byceps.services.tournament.models import RegistrationMode, TournamentMode
from byceps.services.tournament.notifications import (
    discord_dm_service,
    discord_service,
)
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentDiscordOutbox,
)
from byceps.services.tournament.notifications.discord_settings_service import (
    get_or_create_db_discord_settings,
)
from byceps.services.tournament.notifications.models import (
    DiscordDmConfigUpdate,
    DiscordOutboxStatus,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)
from byceps.util.uuid import generate_uuid7

from tests.helpers import generate_token


API_BASE_URL = 'https://discord.com/api/v10'
APPLICATION_ID = '323456789012345678'
CHANNEL_ID = '123456789012345678'


def test_each_party_posts_with_its_own_bot(
    admin_app, make_party, brand, admin_user
):
    party_a = make_party(brand)
    party_b = make_party(brand)
    _configure_bot(party_a, 'token-a', dms_enabled=True)
    # The forum uses the bot also if direct messages are off.
    _configure_bot(party_b, 'token-b', dms_enabled=False)
    row_a_id = _queue_forum_event(party_a, admin_user, '4' * 18)
    row_b_id = _queue_forum_event(party_b, admin_user, '5' * 18)

    with respx.mock(assert_all_called=True) as discord_api:
        route_a = _mock_post(discord_api, '4' * 18)
        route_b = _mock_post(discord_api, '5' * 18)
        discord_service.process_discord_outbox(limit=50)

    assert _authorization(route_a) == 'Bot token-a'
    assert _authorization(route_b) == 'Bot token-b'
    for row_id in (row_a_id, row_b_id):
        db_row = db.session.get(DbTournamentDiscordOutbox, row_id)
        assert db_row.status == DiscordOutboxStatus.sent.value


def test_a_party_without_bot_does_not_stop_the_others(
    admin_app, make_party, brand, admin_user
):
    party_with_bot = make_party(brand)
    party_without_bot = make_party(brand)
    _configure_bot(party_with_bot, 'token-c', dms_enabled=False)
    row_with_bot_id = _queue_forum_event(party_with_bot, admin_user, '6' * 18)
    row_without_bot_id = _queue_forum_event(
        party_without_bot, admin_user, '7' * 18
    )

    with respx.mock(assert_all_called=True) as discord_api:
        route = _mock_post(discord_api, '6' * 18)
        discord_service.process_discord_outbox(limit=50)

    assert _authorization(route) == 'Bot token-c'
    db_sent = db.session.get(DbTournamentDiscordOutbox, row_with_bot_id)
    assert db_sent.status == DiscordOutboxStatus.sent.value
    db_waiting = db.session.get(DbTournamentDiscordOutbox, row_without_bot_id)
    assert db_waiting.status == DiscordOutboxStatus.failed.value


def _configure_bot(party, bot_token, *, dms_enabled):
    discord_dm_service.configure_discord_dm(
        party.id,
        DiscordDmConfigUpdate(
            enabled=dms_enabled,
            application_id=APPLICATION_ID,
            bot_token=bot_token,
            default_event_mask=[],
        ),
    ).unwrap()


def _queue_forum_event(party, admin_user, thread_id):
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-bot-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Bot per Party',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
    ).unwrap()
    db_settings = get_or_create_db_discord_settings(tournament.id)
    db_settings.discord_enabled = True
    db_settings.discord_forum_channel_id = CHANNEL_ID
    db_settings.discord_thread_id = thread_id
    db_settings.discord_event_mask = ['manual_announcement']
    row_id = generate_uuid7()
    db.session.add(
        DbTournamentDiscordOutbox(
            row_id,
            tournament.id,
            'manual_announcement',
            {'title': 'Pause', 'body': 'Essen ist da.'},
            datetime.utcnow() - timedelta(minutes=5),
        )
    )
    db.session.commit()
    return row_id


def _mock_post(discord_api, thread_id):
    return discord_api.post(
        f'{API_BASE_URL}/channels/{thread_id}/messages'
    ).mock(return_value=httpx.Response(200, json={'id': '8' * 18}))


def _authorization(route):
    assert route.call_count == 1
    return route.calls[0].request.headers.get('Authorization')
