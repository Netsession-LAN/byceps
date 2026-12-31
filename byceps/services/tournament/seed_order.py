"""
byceps.services.tournament.seed_order
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Writing a resolved seed order to the participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db

from .dbmodels import DbTournamentParticipant
from .models import ParticipantID, TournamentID


def apply_seed_order(
    tournament_id: TournamentID, final_participant_ids: list[ParticipantID]
) -> str | None:
    """Seed the participants in the given order and let the others
    follow; return an error message if a participant is missing."""
    seed_error = _assign_final_seeds(
        _load_db_participants_by_id(tournament_id, final_participant_ids),
        final_participant_ids,
    )
    if seed_error is not None:
        return seed_error

    _move_other_seeds_behind(tournament_id, final_participant_ids)
    return None


def _load_db_participants_by_id(
    tournament_id: TournamentID, participant_ids: list[ParticipantID]
) -> dict[ParticipantID, DbTournamentParticipant]:
    db_participants = db.session.scalars(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id)
        .filter(DbTournamentParticipant.id.in_(participant_ids))
    ).all()
    return {participant.id: participant for participant in db_participants}


def _assign_final_seeds(
    db_participants_by_id: dict[ParticipantID, DbTournamentParticipant],
    final_participant_ids: list[ParticipantID],
) -> str | None:
    for seed, participant_id in enumerate(final_participant_ids, start=1):
        db_participant = db_participants_by_id.get(participant_id)
        if db_participant is None:
            return gettext(
                'A participant for the seed assignment was not found.'
            )
        db_participant.seed = seed

    return None


def _move_other_seeds_behind(
    tournament_id: TournamentID, final_participant_ids: list[ParticipantID]
) -> None:
    """Renumber the seeds of the participants that are not seeded now, in
    their previous order, behind the seeded ones.

    Seeds also break ties in the rankings of the stages. A participant
    that keeps a seed of its own could overtake a seeded one there, for
    example one that just qualified for the stage to generate.
    """
    db_other_participants = db.session.scalars(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id)
        .filter(DbTournamentParticipant.seed.is_not(None))
        .filter(DbTournamentParticipant.id.not_in(final_participant_ids))
        .order_by(
            DbTournamentParticipant.seed.asc(),
            DbTournamentParticipant.created_at.asc(),
        )
    ).all()
    first_free_seed = len(final_participant_ids) + 1
    for seed, db_participant in enumerate(
        db_other_participants, start=first_free_seed
    ):
        db_participant.seed = seed
