"""
The notifications connect their receivers to the tournament signals.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace

from byceps.services.tournament import signals
from byceps.services.tournament.notifications import signal_handlers


def test_every_receiver_is_connected_once():
    signal_handlers.connect_signals()
    signal_handlers.connect_signals()

    for signal, receiver in signal_handlers._RECEIVERS:
        connected = list(signal.receivers_for(None))
        assert connected.count(receiver) == 1, signal.name


def test_the_deletion_of_a_tournament_deletes_the_notification_data(
    monkeypatch,
):
    deleted = []
    monkeypatch.setattr(
        signal_handlers,
        'delete_notification_data_for_tournament',
        deleted.append,
    )
    signal_handlers.connect_signals()

    signals.tournament_deleting.send(None, tournament_id='t-1')

    assert deleted == ['t-1']


def test_going_live_queues_the_discord_forum_event(monkeypatch):
    queued = []
    monkeypatch.setattr(
        signal_handlers,
        'append_notifications_for_tournament',
        lambda *args, **kwargs: None,
    )
    monkeypatch.setattr(
        signal_handlers,
        'enqueue_discord_event',
        lambda *args, **kwargs: queued.append((args, kwargs)),
    )
    db_tournament = SimpleNamespace(id='t-1', party_id='p-1', slug='cs2')

    signal_handlers.on_tournament_published(
        None, db_tournament=db_tournament, initiator_id='u-1'
    )

    assert queued == [
        (
            ('p-1', 't-1'),
            {'event_name': 'tournament_live', 'payload': {'slug': 'cs2'}},
        )
    ]
