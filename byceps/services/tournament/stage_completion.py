"""
byceps.services.tournament.stage_completion
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Announce completed stages once the transaction that completed them is
committed (signal `stage_completed_committed`).

`stage_completed` is sent inside that transaction, which holds the
tournament only shared. A receiver that wants to change the structure
of the tournament (e.g. draw a stage that follows the completed one)
has to lock it exclusively, and it has to see what other actions have
committed in the meantime (e.g. another stage completed at the same
time). So the action notes the completed stage while it sends
`stage_completed` and announces it again after its commit; receivers of
`stage_completed_committed` then run in a transaction of their own.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass

from byceps.database import db
from byceps.services.party.models import PartyID

from .extensions import load_extensions
from .models import StageID, TournamentID
from .signals import stage_completed_committed


_SESSION_INFO_KEY = 'tournament_completed_stages'


@dataclass(frozen=True, kw_only=True)
class CompletedStage:
    party_id: PartyID
    tournament_id: TournamentID
    stage_id: StageID
    correlation_id: str | None


def note_completed_stage(completed_stage: CompletedStage) -> None:
    """Remember the stage for the announcement after the commit."""
    db.session.info.setdefault(_SESSION_INFO_KEY, []).append(completed_stage)


def announce_committed_stage_completions() -> None:
    """Announce the stages noted since the last announcement.

    Call it right after the commit.
    """
    completed_stages = db.session.info.pop(_SESSION_INFO_KEY, [])
    if not completed_stages:
        return

    load_extensions()
    for completed_stage in completed_stages:
        stage_completed_committed.send(
            None,
            party_id=completed_stage.party_id,
            tournament_id=completed_stage.tournament_id,
            stage_id=completed_stage.stage_id,
            correlation_id=completed_stage.correlation_id,
        )
