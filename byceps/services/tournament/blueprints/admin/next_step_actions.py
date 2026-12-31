"""
byceps.services.tournament.blueprints.admin.next_step_actions
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The next step on the overview of a tournament (see `next_step`) and
its action.

Actions are only offered to those who may manage tournaments; links to
the tabs are offered to everyone.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from flask import g


@dataclass(frozen=True, kw_only=True)
class NextStep:
    """What is to be done next, and the action for it.

    An action is a link (`get`) or a button that posts a form without
    fields (`post`), optionally after a confirmation. If the step is not
    possible now, `refusal` says why.
    """

    text: str
    action_label: str | None = None
    action_endpoint: str | None = None
    action_args: dict[str, Any] = field(default_factory=dict)
    action_method: str = 'get'
    confirmation: str | None = None
    refusal: str | None = None


def _tournament_args(tournament: Any, **extra: Any) -> dict[str, Any]:
    return {
        'party_id': tournament.party_id,
        'tournament_id': tournament.id,
        **extra,
    }


def manage_action(
    tournament: Any, label: str, endpoint: str, **options: Any
) -> dict[str, Any]:
    """Return the action, if the user may manage tournaments."""
    if not g.user.has_permission('tournament.manage'):
        return {}

    return {
        'action_label': label,
        'action_endpoint': endpoint,
        'action_args': _tournament_args(tournament, **options.pop('args', {})),
        **options,
    }


def tab_link(tournament: Any, label: str, tab: str) -> dict[str, Any]:
    return {
        'action_label': label,
        'action_endpoint': '.view',
        'action_args': _tournament_args(tournament, tab=tab),
    }
