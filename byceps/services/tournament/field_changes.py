"""
byceps.services.tournament.field_changes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether admins may change the field of a tournament right now, i.e.
add players and manage teams on behalf of participants.

By default, only while the tournament is a draft. Extensions can
register a policy that decides for some tournaments (e.g. a field that
may still change until the first stage is generated); a policy returns
`None` for tournaments it does not decide about.

A policy is asked about a participant when an admin changes one (e.g.
the members of a team), and without one when an admin adds a new
participant.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable

from .extensions import load_extensions
from .models import ParticipantID, Tournament, TournamentStatus


FieldChangePolicy = Callable[[Tournament, ParticipantID | None], bool | None]


_policies: list[FieldChangePolicy] = []


def register_field_change_policy(policy: FieldChangePolicy) -> None:
    _policies.append(policy)


def may_change_field(
    tournament: Tournament, participant_id: ParticipantID | None = None
) -> bool:
    """Return `True` if admins may change the field right now – the
    participant, if given, or else add one."""
    load_extensions()
    for policy in _policies:
        decision = policy(tournament, participant_id)
        if decision is not None:
            return decision

    return tournament.status == TournamentStatus.draft
