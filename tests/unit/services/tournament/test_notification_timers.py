"""
The notifications add the check-in reminders to the timer tasks.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament.notifications import extension
from byceps.services.tournament.notifications.checkin_reminders import (
    send_due_checkin_reminders,
)


def test_checkin_reminders_are_a_timer_task():
    tasks = extension.get_timer_tasks()

    assert [task.run for task in tasks] == [send_due_checkin_reminders]
    assert tasks[0].message.format(count=2) == (
        'sent check-in reminders for 2 tournament(s)'
    )
