"""
byceps.services.tournament.checkin_windows
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which check-in window applies to a stage or a participant.

By default, that is the window of the tournament (`checkin_open_at`
and `checkin_close_at`) for every stage and every participant.
Extensions can register a resolver that returns another window for some
stages or participants (e.g. a part of the field that plays on another
day); a resolver returns `None` for those it does not decide about.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from .extensions import load_extensions
from .models import ParticipantID, StageID, Tournament


@dataclass(frozen=True, kw_only=True)
class CheckinWindow:
    open_at: datetime | None
    close_at: datetime | None

    @property
    def is_active(self) -> bool:
        return self.open_at is not None and self.close_at is not None


CheckinWindowResolver = Callable[
    [Tournament, StageID | None, ParticipantID | None], CheckinWindow | None
]


_resolvers: list[CheckinWindowResolver] = []


def register_checkin_window_resolver(resolver: CheckinWindowResolver) -> None:
    _resolvers.append(resolver)


def get_checkin_window(
    tournament: Tournament,
    *,
    stage_id: StageID | None = None,
    participant_id: ParticipantID | None = None,
) -> CheckinWindow:
    """Return the check-in window for the stage and participant, if
    given, or for the tournament as a whole."""
    load_extensions()
    for resolver in _resolvers:
        window = resolver(tournament, stage_id, participant_id)
        if window is not None:
            return window

    return CheckinWindow(
        open_at=tournament.checkin_open_at,
        close_at=tournament.checkin_close_at,
    )
