"""
byceps.services.tournament.notifications.extension
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Hook the notifications into the tournament core (see
`byceps.services.tournament.extensions`).

The notifications are active once their parts are registered on the
tournament blueprints: then their signal receivers get connected.

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import cast

from flask import Blueprint, Flask
from flask.blueprints import BlueprintSetupState

from byceps.services.metrics.metrics_service import register_metric_collector

from byceps.services.tournament.timers import TimerTask

from .blueprints.admin.registration import register_admin_parts
from .blueprints.site.registration import register_site_parts
from .checkin_reminders import send_due_checkin_reminders
from .metrics_service import collect_metrics
from .signal_handlers import connect_signals


def register_admin(blueprint: Blueprint) -> None:
    register_admin_parts(blueprint)
    blueprint.record_once(_init_admin_app)


def register_site(blueprint: Blueprint) -> None:
    register_site_parts(blueprint)
    blueprint.record_once(lambda _state: connect_signals())


def get_timer_tasks() -> list[TimerTask]:
    return [
        TimerTask(
            run=send_due_checkin_reminders,
            message='sent check-in reminders for {count} tournament(s)',
        ),
    ]


def _init_admin_app(state: BlueprintSetupState) -> None:
    connect_signals()
    register_metric_collector(cast(Flask, state.app), collect_metrics)
