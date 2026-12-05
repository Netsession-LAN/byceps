"""The notifications connect their receivers to the tournament signals."""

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
