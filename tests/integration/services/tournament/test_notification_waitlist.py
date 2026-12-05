"""
Whoever has not got a place from the waiting list at the draw is told
so, if the waiting list sends its signal (it does only if the
tournament asks for it).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import signals
from byceps.services.tournament.notifications import (
    browser_push_outbox_message,
    signal_handlers,
)
from byceps.services.tournament.notifications.blueprints.admin.event_choices import (
    DISCORD_DM_EVENT_CHOICES,
)
from byceps.services.tournament.notifications.browser_push_service import (
    BROWSER_PUSH_SUPPORTED_NOTIFICATION_KINDS,
)
from byceps.services.tournament.notifications.dbmodels import (
    DbTournamentNotification,
)
from byceps.services.tournament.notifications.discord_dm_config import (
    DISCORD_DM_SUPPORTED_NOTIFICATION_KINDS,
)
from byceps.services.tournament.notifications.discord_parts_dm_embed import (
    get_discord_dm_event_meta,
)
from byceps.util.uuid import generate_uuid7

from .service_test_helpers import _create_solo_duel, _make_users


KIND = 'waitlist_released'


def _notifications(tournament_id) -> list[DbTournamentNotification]:
    return list(
        db.session.scalars(
            select(DbTournamentNotification).filter_by(
                tournament_id=tournament_id, kind=KIND
            )
        )
    )


def test_the_signal_of_the_waiting_list_is_noted_for_the_player(
    admin_app, party, admin_user, make_user
):
    signal_handlers.connect_signals()
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-released-', 'NS Released'
    )
    (player,) = _make_users(make_user, 'NS_Released_', 1)
    participant_id = generate_uuid7()

    signals.tournament_signals.signal('waitlist-released').send(
        None,
        tournament_id=tournament.id,
        user_id=player.id,
        participant_id=participant_id,
        occurred_at=datetime.utcnow(),
    )

    (notification,) = _notifications(tournament.id)
    assert notification.user_id == player.id
    assert notification.payload_json['participant_id'] == str(participant_id)
    assert notification.payload_json['tournament_title'] == 'NS Released'
    assert notification.payload_json['url'].endswith(tournament.slug)


def test_an_unknown_tournament_is_ignored(admin_app):
    tournament_id = generate_uuid7()

    signal_handlers.on_waitlist_released(
        None,
        tournament_id=tournament_id,
        user_id=generate_uuid7(),
        participant_id=generate_uuid7(),
        occurred_at=datetime.utcnow(),
    )

    assert _notifications(tournament_id) == []


def test_the_text_names_the_tournament(admin_app):
    with admin_app.test_request_context():
        body = browser_push_outbox_message._build_browser_push_body(
            KIND, {'tournament_title': 'CS2'}, None
        )

    # The default language of the test application is German.
    assert body == (
        'Das Turnier CS2 wurde ausgelost. '
        'Für dich ist leider kein Platz frei geworden.'
    )


def test_browser_and_discord_message_can_carry_it(admin_app):
    with admin_app.test_request_context():
        label = str(get_discord_dm_event_meta(KIND)['label'])

    assert KIND in BROWSER_PUSH_SUPPORTED_NOTIFICATION_KINDS
    assert KIND in DISCORD_DM_SUPPORTED_NOTIFICATION_KINDS
    assert KIND in dict(DISCORD_DM_EVENT_CHOICES)
    assert label == 'Kein Platz von der Warteliste'
