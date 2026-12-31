"""
State of one lifecycle run: the fixtures it uses, the entrants it
created, what happened on the way, and the match state transitions.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select

from byceps.database import db
from byceps.services.party.models import Party
from byceps.services.tournament.dbmodels import DbTournamentMatch
from byceps.services.tournament.models import ParticipantID, Tournament
from byceps.services.user.models import User

from .cases import Case


# Fact of a stage the driver drew by hand, followed by its ID.
DRAWN_BY_HAND = 'drawn by hand'


def drawn_by_hand(stage_id) -> str:
    return f'{DRAWN_BY_HAND} {stage_id}'


@dataclass(frozen=True, kw_only=True)
class Env:
    """The test fixtures a lifecycle needs."""

    admin: User
    make_party: Callable[[], Party]
    make_user: Callable[[str], User]
    make_ticket_category: Callable[..., Any]


@dataclass(kw_only=True)
class Entrant:
    """A registration as the driver made it."""

    participant_id: ParticipantID
    manager: User
    members: list[User]
    is_team: bool
    ready: bool = True
    missed_checkin: bool = False
    # How the entrant dropped out (see `cases.DROPOUTS`), if at all.
    dropout: str | None = None


@dataclass(kw_only=True)
class World:
    case: Case
    env: Env
    party: Party
    tournament: Tournament
    entrants: list[Entrant] = field(default_factory=list)
    ticket_category: Any = None
    # Errors the driver did not expect (stage name: message).
    errors: list[str] = field(default_factory=list)
    # Errors that are the expected outcome of a step.
    expected_errors: list[str] = field(default_factory=list)
    transitions: set[tuple[str, str]] = field(default_factory=set)
    match_states: dict[Any, str] = field(default_factory=dict)
    statuses_seen: list[str] = field(default_factory=list)
    course_applied: bool = False
    canceled_on_purpose: bool = False
    dropout_done: bool = False
    # Facts of the run the known findings depend on (e.g. a redone
    # match had free places).
    facts: set[str] = field(default_factory=set)

    @property
    def party_id(self):
        return self.party.id

    @property
    def tournament_id(self):
        return self.tournament.id

    def entrant_by_participant_id(self, participant_id) -> Entrant | None:
        return next(
            (e for e in self.entrants if e.participant_id == participant_id),
            None,
        )

    def note_error(self, step: str, message: str) -> None:
        self.errors.append(f'{step}: {message}')

    def observe(self) -> None:
        """Record the state transitions of all matches since the last
        observation (raw database states, not display states)."""
        db.session.expire_all()
        rows = db.session.execute(
            select(DbTournamentMatch.id, DbTournamentMatch.state).filter_by(
                tournament_id=self.tournament_id
            )
        ).all()
        current = {match_id: state for match_id, state in rows}
        for match_id, state in current.items():
            previous = self.match_states.get(match_id, 'created')
            if previous != state:
                self.transitions.add((previous, state))
        for match_id in self.match_states.keys() - current.keys():
            self.transitions.add((self.match_states[match_id], 'deleted'))
        self.match_states = current
