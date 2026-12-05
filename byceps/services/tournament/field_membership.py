"""
byceps.services.tournament.field_membership
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Who makes up the field of a tournament.

By default, every active participant belongs to the field, and a
registration beyond the participant limit is refused. Extensions can
change that (e.g. with a waiting list):

-   A field filter names participants that are registered, but do not
    (yet) belong to the field. Wherever the core counts or draws the
    field – the participant limit, the lists of participants, the seeds,
    the check-in counts and the draw – it leaves them out. Otherwise they
    stay registered: they can check in, form their team and leave.
-   A registration overflow handler takes a registration that the
    participant limit would refuse.
-   A field closing handler is called before a stage of the tournament
    is drawn and when its check-in is ended early, within the caller's
    transaction and with the tournament locked.
-   A field manager check tells whether an extension decides who takes
    part in a tournament (e.g. by parts of the field or by tickets), so
    that other extensions can stay out of it without knowing it.

Without registered extensions, nothing changes.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from .dbmodels import DbTournamentParticipant
from .extensions import load_extensions
from .models import ParticipantID, Tournament, TournamentID


# Return those of the participants of the tournaments that do not belong
# to the field.
FieldFilter = Callable[[set[TournamentID]], set[ParticipantID]]


@dataclass(frozen=True, kw_only=True)
class RegistrationOverflowHandler:
    """Takes registrations beyond the participant limit."""

    # whether it takes them for the tournament
    accepts: Callable[[Tournament], bool]
    # take the participant just registered beyond the limit (within the
    # caller's transaction)
    take: Callable[[Tournament, ParticipantID], None]


FieldClosingHandler = Callable[[Tournament], None]


FieldManagerCheck = Callable[[TournamentID], bool]


_field_filters: list[FieldFilter] = []
_overflow_handlers: list[RegistrationOverflowHandler] = []
_closing_handlers: list[FieldClosingHandler] = []
_manager_checks: list[FieldManagerCheck] = []


# field


def register_field_filter(field_filter: FieldFilter) -> None:
    _field_filters.append(field_filter)


def get_participant_ids_outside_field(
    tournament_ids: Iterable[TournamentID],
) -> set[ParticipantID]:
    """Return the participants of the tournaments that are registered,
    but do not belong to their field."""
    load_extensions()
    tournament_id_set = set(tournament_ids)
    participant_ids: set[ParticipantID] = set()
    for field_filter in _field_filters:
        participant_ids.update(field_filter(tournament_id_set))

    return participant_ids


def filter_field(statement: Any, tournament_ids: Iterable[TournamentID]) -> Any:
    """Leave the participants out of the statement (that selects from
    the participants) that do not belong to the field."""
    participant_ids = get_participant_ids_outside_field(tournament_ids)
    if not participant_ids:
        return statement

    return statement.filter(DbTournamentParticipant.id.not_in(participant_ids))


def is_in_field(
    tournament_id: TournamentID, participant_id: ParticipantID
) -> bool:
    return participant_id not in get_participant_ids_outside_field(
        {tournament_id}
    )


# registrations beyond the limit


def register_registration_overflow_handler(
    handler: RegistrationOverflowHandler,
) -> None:
    _overflow_handlers.append(handler)


def find_registration_overflow_handler(
    tournament: Tournament,
) -> RegistrationOverflowHandler | None:
    """Return the handler that takes registrations beyond the limit of
    the tournament, if any."""
    load_extensions()
    for handler in _overflow_handlers:
        if handler.accepts(tournament):
            return handler

    return None


# closing the field


def register_field_closing_handler(handler: FieldClosingHandler) -> None:
    _closing_handlers.append(handler)


def close_field(tournament: Tournament) -> None:
    """Let the extensions complete the field before it is drawn, or when
    the check-in has been ended."""
    load_extensions()
    for handler in _closing_handlers:
        handler(tournament)


# extensions that decide who takes part


def register_field_manager_check(check: FieldManagerCheck) -> None:
    _manager_checks.append(check)


def is_field_managed_by_extension(tournament_id: TournamentID) -> bool:
    """Return whether an extension decides who takes part in the
    tournament."""
    load_extensions()
    return any(check(tournament_id) for check in _manager_checks)
