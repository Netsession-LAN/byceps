"""
byceps.services.tournament.notifications.blueprints.admin.event_choices
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Events that can be posted to a Discord forum thread or sent as Discord
direct messages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import lazy_gettext


DISCORD_DM_EVENT_CHOICES = [
    ('tournament_live', lazy_gettext('Tournament live')),
    ('tournament_canceled', lazy_gettext('Tournament canceled')),
    ('checkin_open', lazy_gettext('Check-in open')),
    ('match_ready', lazy_gettext('Match ready')),
    ('flatout2_host_assigned', lazy_gettext('FlatOut 2 host assigned')),
    ('result_submitted', lazy_gettext('Result submitted')),
    ('waitlist_released', lazy_gettext('No place from the waiting list')),
]
DISCORD_FORUM_EVENT_CHOICES = [
    ('manual_announcement', lazy_gettext('Manual tournament announcement')),
    ('match_completed', lazy_gettext('Match finished')),
    ('stage_started', lazy_gettext('Stage started')),
    ('tournament_canceled', lazy_gettext('Tournament canceled')),
    ('tournament_finished', lazy_gettext('Tournament finished')),
    ('tournament_live', lazy_gettext('Tournament live')),
]
