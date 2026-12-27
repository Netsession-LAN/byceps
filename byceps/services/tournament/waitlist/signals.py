"""
byceps.services.tournament.waitlist.signals
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Signals of the waiting list.

They belong to the namespace of the tournament signals, so another part
(e.g. the notifications) can connect to them by name without importing
the waiting list.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.signals import tournament_signals


# A participant still waiting when the field was drawn has left the
# waiting list without a place; sent only if the tournament asks to tell
# them (kwargs: `tournament_id`, `user_id`, `participant_id`,
# `occurred_at`).
waitlist_released = tournament_signals.signal('waitlist-released')
