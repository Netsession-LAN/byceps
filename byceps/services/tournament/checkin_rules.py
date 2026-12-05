"""
byceps.services.tournament.checkin_rules
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Whether a participant may be checked in now, or have the check-in taken
back – one rule for players and admins.

- Never once the tournament is over, never for a participant that has
    left, and never once a stage has been drawn that the participant's
    check-in decides about (the bracket stands; a missed check-in stays
    missed).
- A player (solo, or the captain of a ready team) only while the
    window is open.
- An admin while the tournament is running, also outside the window
    (e.g. for a player with trouble at their seat); in a draft, only
    while the window is open.

Checking in a participant that is checked in already (or taking back a
check-in that is not there) changes nothing and is no error.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db

from .checkin_windows import CheckinWindow, get_checkin_window
from .dbmodels import DbTournamentStage
from .models import (
    ParticipantStatus,
    Tournament,
    TournamentStatus,
)
from .stage_drawn import has_drawn_entrants
from .tournament_situation import check_action, TournamentAction


_READY_STATUSES = frozenset({ParticipantStatus.ready, ParticipantStatus.locked})


@dataclass(frozen=True, kw_only=True)
class _Situation:
    tournament: Tournament
    window: CheckinWindow
    drawn_windows: list[CheckinWindow] | None
    now: datetime

    def is_open(self) -> bool:
        return (
            self.window.open_at is not None
            and self.window.close_at is not None
            and self.window.open_at <= self.now <= self.window.close_at
        )

    def is_final(self) -> bool:
        drawn_windows = self.drawn_windows
        if drawn_windows is None:
            drawn_windows = get_drawn_checkin_windows(self.tournament)
        return self.window in drawn_windows


def get_checkin_refusal(
    tournament: Tournament,
    participant: Any | None,
    *,
    by_admin: bool,
    now: datetime | None = None,
    drawn_windows: list[CheckinWindow] | None = None,
) -> str | None:
    """Return why the participant (a participant or its database row)
    must not be checked in, or have the check-in taken back, now; or
    `None`.

    Pass `drawn_windows` (see `get_drawn_checkin_windows`) when asking
    for many participants.
    """
    participant_id = participant.id if participant is not None else None
    situation = _Situation(
        tournament=tournament,
        window=get_checkin_window(tournament, participant_id=participant_id),
        drawn_windows=drawn_windows,
        now=now or datetime.utcnow(),
    )

    situation_refusal = _get_situation_refusal(situation)
    if situation_refusal is not None:
        return situation_refusal

    status = _get_status(participant)
    if by_admin:
        return _get_admin_refusal(situation, status)

    return _get_player_refusal(situation, status)


def _get_status(participant: Any | None) -> ParticipantStatus | None:
    if participant is None:
        return None
    return ParticipantStatus(
        getattr(participant.status, 'value', participant.status)
    )


def _get_situation_refusal(situation: _Situation) -> str | None:
    situation_check = check_action(
        situation.tournament.status, TournamentAction.check_in
    )
    if situation_check.is_err():
        return situation_check.unwrap_err()

    if not situation.window.is_active:
        return gettext('This tournament has no check-in.')

    return None


def _get_admin_refusal(
    situation: _Situation, status: ParticipantStatus | None
) -> str | None:
    if status is None:
        return gettext('Unknown participant.')
    if status == ParticipantStatus.dropped:
        return gettext('The participant has already been withdrawn.')
    if situation.is_final():
        return _get_final_message()
    if (
        situation.tournament.status == TournamentStatus.draft
        and not situation.is_open()
    ):
        return gettext(
            'In a draft, participants can only be checked in while the '
            'check-in is open.'
        )
    return None


def _get_player_refusal(
    situation: _Situation, status: ParticipantStatus | None
) -> str | None:
    if not situation.is_open():
        return gettext('The check-in is not open right now.')
    if status is None:
        return gettext(
            'You are not registered, or only the team captain can check in the '
            'team.'
        )
    if status == ParticipantStatus.dropped:
        return gettext('You are not registered for this tournament.')
    return _get_ready_player_refusal(situation, status)


def _get_ready_player_refusal(
    situation: _Situation, status: ParticipantStatus
) -> str | None:
    if situation.is_final():
        return _get_final_message()
    if status not in _READY_STATUSES:
        return gettext('The team is not ready yet and cannot check in.')
    return None


def _get_final_message() -> str:
    return gettext('The check-in is over: the matches have been drawn.')


def get_drawn_checkin_windows(tournament: Tournament) -> list[CheckinWindow]:
    """Return the check-in windows of the stages participants have been
    drawn into."""
    db_stages = db.session.execute(
        select(DbTournamentStage.id, DbTournamentStage.settings_json).filter_by(
            tournament_id=tournament.id
        )
    ).all()
    return [
        get_checkin_window(tournament, stage_id=stage_id)
        for stage_id, settings in db_stages
        if has_drawn_entrants(stage_id, dict(settings or {}))
    ]
