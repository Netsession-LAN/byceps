"""
The time-driven tasks of the core and the extensions run together.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import extensions, timers
from byceps.services.tournament.timers import TimerTask


def test_messages_only_for_tasks_that_did_work():
    tasks = [
        TimerTask(run=lambda: 2, message='did {count} thing(s)'),
        TimerTask(run=lambda: 0, message='never shown'),
    ]

    assert timers.run_timer_tasks(tasks) == ['did 2 thing(s)']


def test_core_tasks_come_first_then_extension_tasks(monkeypatch):
    extra = TimerTask(run=lambda: 1, message='extra')
    monkeypatch.setattr(timers, 'get_extension_timer_tasks', lambda: [extra])

    assert timers.get_timer_tasks() == [*timers.CORE_TIMER_TASKS, extra]


def test_extension_timer_tasks_are_collected(monkeypatch):
    task = TimerTask(run=lambda: 1, message='x')
    with_tasks = type(
        'M', (), {'get_timer_tasks': staticmethod(lambda: [task])}
    )
    without_tasks = type('M', (), {})
    monkeypatch.setattr(
        extensions, '_load_extensions', lambda: [with_tasks, without_tasks]
    )

    assert extensions.get_extension_timer_tasks() == [task]
