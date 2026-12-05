"""
byceps.services.tournament.self_registration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether users enter and leave a tournament themselves on the site.

By default they do (while the registration is open). Extensions can
register a policy that takes this from the users of some tournaments
(e.g. where a ticket is the registration); a policy returns the message
that tells the users why, or `None` for tournaments it does not decide
about.

Admins still add and remove participants as before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable

from .extensions import load_extensions
from .models import Tournament


SelfRegistrationPolicy = Callable[[Tournament], str | None]


_policies: list[SelfRegistrationPolicy] = []


def register_self_registration_policy(policy: SelfRegistrationPolicy) -> None:
    _policies.append(policy)


def get_self_registration_refusal(tournament: Tournament) -> str | None:
    """Return why users do not enter or leave the tournament
    themselves, or `None` if they do."""
    load_extensions()
    for policy in _policies:
        refusal = policy(tournament)
        if refusal is not None:
            return refusal

    return None
