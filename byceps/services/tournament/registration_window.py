"""
byceps.services.tournament.registration_window
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether users may enter or withdraw from a tournament on the site right
now – the counterpart of `field_changes` for the site.

By default, users enter while the tournament is a draft and its
registration is open (and the deadline has not passed), and withdraw
while it is a draft. Extensions can register a policy that decides for
some tournaments (e.g. a registration that stays open after the start);
a policy returns `Ok` or an `Err` with the message that tells the users
why not, or `None` for tournaments it does not decide about.

Admins still add and remove participants as before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from enum import Enum

from byceps.util.result import Result

from . import domain_service
from .extensions import load_extensions
from .models import Tournament


RegistrationAction = Enum('RegistrationAction', ['enter', 'withdraw'])


RegistrationWindowPolicy = Callable[
    [Tournament, RegistrationAction, datetime], Result[None, str] | None
]


_policies: list[RegistrationWindowPolicy] = []


def register_registration_window_policy(
    policy: RegistrationWindowPolicy,
) -> None:
    _policies.append(policy)


def find_registration_window_decision(
    tournament: Tournament, action: RegistrationAction, now: datetime
) -> Result[None, str] | None:
    """Return the decision of the first policy that decides about the
    tournament, or `None` if the default applies."""
    load_extensions()
    for policy in _policies:
        decision = policy(tournament, action, now)
        if decision is not None:
            return decision

    return None


def get_entry_window_refusal(
    tournament: Tournament, now: datetime
) -> str | None:
    """Return why users may not enter the tournament now, if so."""
    decision = find_registration_window_decision(
        tournament, RegistrationAction.enter, now
    )
    if decision is None:
        decision = domain_service.validate_registration_open(tournament, now)

    return decision.unwrap_err() if decision.is_err() else None


def get_withdrawal_window_refusal(
    tournament: Tournament, now: datetime
) -> str | None:
    """Return why users may not withdraw from the tournament now, if
    so."""
    decision = find_registration_window_decision(
        tournament, RegistrationAction.withdraw, now
    )
    if decision is None:
        return domain_service.get_deregistration_status_error(tournament)

    return decision.unwrap_err() if decision.is_err() else None
