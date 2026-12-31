"""
byceps.services.tournament.notifications.signal_handlers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Connect the notifications to the signals of the tournament core.

The core sends its signals inside the transaction of the action, so the
receivers add their notifications and outbox rows to it and do not
commit (except for the `…_committed` signals).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from blinker import Signal

from byceps.database import db
from byceps.services.tournament import signals
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import ParticipantID, TournamentID
from byceps.services.tournament.site_paths import (
    build_site_tournament_overview_path,
)
from byceps.services.user.models import UserID

from . import signal_handlers_matches as matches
from .discord_forum_threads import sync_discord_thread_for_tournament
from .discord_payloads import build_discord_tournament_finished_payload
from .discord_service import enqueue_discord_event
from .discord_settings_service import is_discord_forum_enabled
from .notification_append import append_notification
from .notification_cleanup import delete_notification_data_for_tournament
from .notification_service import append_notifications_for_tournament


def connect_signals() -> None:
    """Connect the receivers to the tournament signals.

    Connecting again has no effect.
    """
    for signal, receiver in _RECEIVERS:
        signal.connect(receiver)


def on_tournament_published(
    sender, *, db_tournament: DbTournament, initiator_id: UserID
) -> None:
    _notify_tournament_participants(
        db_tournament, initiator_id, 'tournament_live'
    )
    enqueue_discord_event(
        db_tournament.party_id,
        db_tournament.id,
        event_name='tournament_live',
        payload={'slug': db_tournament.slug},
    )


def on_tournament_published_committed(
    sender, *, db_tournament: DbTournament
) -> None:
    sync_discord_thread_for_tournament(db_tournament)


def on_tournament_updated_committed(
    sender, *, db_tournament: DbTournament
) -> None:
    if is_discord_forum_enabled(db_tournament.id):
        sync_discord_thread_for_tournament(db_tournament)


def on_tournament_closed(
    sender, *, db_tournament: DbTournament, initiator_id: UserID
) -> None:
    _notify_tournament_participants(
        db_tournament, initiator_id, 'tournament_closed'
    )
    enqueue_discord_event(
        db_tournament.party_id,
        db_tournament.id,
        event_name='tournament_finished',
        payload=build_discord_tournament_finished_payload(db_tournament),
    )


def on_tournament_canceled(
    sender, *, db_tournament: DbTournament, initiator_id: UserID
) -> None:
    _notify_tournament_participants(
        db_tournament, initiator_id, 'tournament_canceled'
    )
    enqueue_discord_event(
        db_tournament.party_id,
        db_tournament.id,
        event_name='tournament_canceled',
        payload={'slug': db_tournament.slug},
    )


def on_tournament_deleting(sender, *, tournament_id: TournamentID) -> None:
    delete_notification_data_for_tournament(tournament_id)


def on_stage_started(
    sender,
    *,
    party_id: Any,
    tournament_id: TournamentID,
    stage_id: Any,
    stage_name: str,
) -> None:
    enqueue_discord_event(
        party_id,
        tournament_id,
        event_name='stage_started',
        payload={'stage_id': str(stage_id), 'stage_name': stage_name},
    )


def on_participant_registered(
    sender,
    *,
    tournament_id: TournamentID,
    user_id: UserID,
    participant_id: ParticipantID,
    occurred_at: datetime,
) -> None:
    append_notification(
        tournament_id=tournament_id,
        user_id=user_id,
        kind='registration_created',
        payload={'participant_id': str(participant_id)},
        created_at=occurred_at,
    )


def on_participant_disqualified(
    sender,
    *,
    tournament_id: TournamentID,
    db_participant: DbTournamentParticipant,
    reason_code: str,
    occurred_at: datetime,
) -> None:
    """Tell the participant's manager (if any)."""
    if db_participant.manager_user_id is None:
        return

    append_notification(
        tournament_id=tournament_id,
        user_id=db_participant.manager_user_id,
        kind='participant_disqualified',
        payload={
            'participant_id': str(db_participant.id),
            'reason_code': reason_code,
        },
        created_at=occurred_at,
    )


def on_waitlist_released(
    sender,
    *,
    tournament_id: TournamentID,
    user_id: UserID,
    participant_id: ParticipantID,
    occurred_at: datetime,
) -> None:
    """Tell whoever has not got a place from the waiting list at the
    draw (sent only if the tournament asks for it)."""
    db_tournament = db.session.get(DbTournament, tournament_id)
    if db_tournament is None:
        return

    append_notification(
        tournament_id=tournament_id,
        user_id=user_id,
        kind='waitlist_released',
        payload={
            'participant_id': str(participant_id),
            'slug': db_tournament.slug,
            'tournament_title': db_tournament.title,
            'url': build_site_tournament_overview_path(db_tournament.slug),
        },
        created_at=occurred_at,
    )


def _notify_tournament_participants(
    db_tournament: DbTournament, initiator_id: UserID, kind: str
) -> None:
    append_notifications_for_tournament(
        db_tournament.id,
        actor_user_id=initiator_id,
        kind=kind,
        payload={
            'slug': db_tournament.slug,
            'url': build_site_tournament_overview_path(db_tournament.slug),
        },
    )


_RECEIVERS: list[tuple[Signal, Callable[..., Any]]] = [
    (signals.tournament_published, on_tournament_published),
    (
        signals.tournament_published_committed,
        on_tournament_published_committed,
    ),
    (signals.tournament_updated_committed, on_tournament_updated_committed),
    (signals.tournament_closed, on_tournament_closed),
    (signals.tournament_canceled, on_tournament_canceled),
    (signals.tournament_deleting, on_tournament_deleting),
    (signals.stage_started, on_stage_started),
    (signals.participant_registered, on_participant_registered),
    (signals.participant_disqualified, on_participant_disqualified),
    # Sent by the waiting list, if installed (connected by name, so the
    # notifications do not depend on it).
    (
        signals.tournament_signals.signal('waitlist-released'),
        on_waitlist_released,
    ),
    *matches.RECEIVERS,
]
