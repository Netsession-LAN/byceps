"""
byceps.services.tournament.timers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Time-driven tasks of the tournament system, run regularly by the
`run-tournament-timers` command (e.g. every minute).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .confirmation_timeout import resolve_pending_confirmations
from .extensions import get_extension_timer_tasks


@dataclass(frozen=True, kw_only=True)
class TimerTask:
    run: Callable[[], int]  # returns the number of handled items
    message: str  # with `{count}`, shown if items were handled


CORE_TIMER_TASKS = [
    TimerTask(
        run=resolve_pending_confirmations,
        message='sent {count} unconfirmed result(s) to admin review',
    ),
]


def get_timer_tasks() -> list[TimerTask]:
    """Return the tasks of the core and of the active extensions."""
    return CORE_TIMER_TASKS + get_extension_timer_tasks()


def run_timer_tasks(tasks: list[TimerTask]) -> list[str]:
    """Run each task once; return the messages of tasks that did work."""
    messages = []
    for task in tasks:
        count = task.run()
        if count:
            messages.append(task.message.format(count=count))
    return messages
