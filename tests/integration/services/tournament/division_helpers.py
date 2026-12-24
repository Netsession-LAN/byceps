"""
Shared helpers for the tests of the divisions.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import registration_service
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
)
from byceps.services.tournament.divisions import (
    division_assignment,
    division_service,
    division_stages,
    extension,  # noqa: F401  # registers the hooks
)
from byceps.services.tournament.divisions.dbmodels import (
    DbTournamentDivisionParticipant,
)
from byceps.services.tournament.divisions.models import DivisionFields
from byceps.services.tournament.models import StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _give_tickets,
    _make_users,
)


NO_THIRD_PLACE = {'include_consolation_final': False}


def create_tournament(party, admin_user):
    return _create_solo_duel(
        party.id, admin_user, 'tournament-division-', 'NS Divisions'
    )


def create_division(party, tournament, admin_user, name, **fields):
    result = division_service.create_division(
        party.id, tournament.id, DivisionFields(name=name, **fields), admin_user
    )
    assert result.is_ok(), result
    return result.unwrap()


def create_division_with_stage(party, tournament, admin_user, name, **fields):
    division = create_division(party, tournament, admin_user, name, **fields)
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        name,
        NO_THIRD_PLACE,
    )
    assert division_stages.set_division_stage(
        party.id, tournament.id, division.id, stage.id, admin_user
    ).is_ok()
    return division, stage


def register_players(party, tournament, make_user, make_ticket_category, n):
    """Register `n` players; return their participant IDs in order."""
    players = _make_users(make_user, 'NS_Div_', n)
    _give_tickets(party.id, players, make_ticket_category)
    participant_ids = []
    for player in players:
        result = registration_service.register_user(
            party.id, tournament.id, player
        )
        assert result.is_ok()
        participant_ids.append(_participant_id_of(tournament.id, player.id))
    return players, participant_ids


def _participant_id_of(tournament_id, user_id):
    return db.session.scalar(
        select(DbTournamentParticipant.id).filter_by(
            tournament_id=tournament_id, user_id=user_id
        )
    )


def assign(party, tournament, admin_user, participant_id, division_id):
    return division_assignment.assign_participant(
        party.id,
        tournament.id,
        division_assignment.Assignment(
            participant_id=participant_id, division_id=division_id
        ),
        admin_user,
    )


def members_of(division_id) -> set:
    db.session.expire_all()
    return set(
        db.session.scalars(
            select(DbTournamentDivisionParticipant.participant_id).filter_by(
                division_id=division_id
            )
        ).all()
    )


def drawn_in(stage_id) -> set:
    db.session.expire_all()
    return set(
        db.session.scalars(
            select(DbTournamentMatchSlot.participant_id)
            .join(
                DbTournamentMatch,
                DbTournamentMatch.id == DbTournamentMatchSlot.match_id,
            )
            .filter(DbTournamentMatch.stage_id == stage_id)
            .filter(DbTournamentMatchSlot.participant_id.is_not(None))
        ).all()
    )
