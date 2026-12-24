"""
A tournament with several qualifier stages, each one played by a part
of the field, and a final stage filled with their qualifiers.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import match_queries, tournament_queries
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentStage,
)
from byceps.services.tournament.models import StageType

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)

from tests.helpers import generate_token


@dataclass(frozen=True, kw_only=True)
class QualifierField:
    tournament: Any
    sources: list[Any]
    final: Any
    participant_ids: list[list[Any]]  # per source


def make_qualifier_field(
    party, admin_user, make_user, make_ticket_category, *, sizes, top_n, **final
) -> QualifierField:
    """Create and publish the tournament, draw the qualifier stages."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-qf-', 'NS Qualifier Finals'
    )
    players = _make_users(make_user, 'NS_QF_', sum(sizes))
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    participant_ids = _split_field(party, tournament, players, sizes)
    sources = [
        _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.single_elimination,
            f'Day {number}',
            {
                'participant_source_mode': 'builder_fixed_participants',
                'builder_fixed_participant_ids': [str(pid) for pid in ids],
            },
        )
        for number, ids in enumerate(participant_ids, start=1)
    ]
    final_stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(s.id) for s in sources],
            'qualifier_top_n': top_n,
            **final,
        },
    )
    _publish(party.id, tournament.id, admin_user)
    for source in sources:
        _generate_matches(party.id, tournament.id, source.id, admin_user)
    return QualifierField(
        tournament=tournament,
        sources=sources,
        final=final_stage,
        participant_ids=participant_ids,
    )


def _split_field(party, tournament, players, sizes) -> list[list[Any]]:
    participant_id_by_user_id = {
        participant.user_id: participant.id
        for participant in tournament_queries.get_participants_for_tournament(
            party.id, tournament.id
        )
    }
    ids = [participant_id_by_user_id[player.id] for player in players]
    parts = []
    for size in sizes:
        parts.append(ids[:size])
        ids = ids[size:]
    return parts


def ready_matches_of(party, tournament, stage_id) -> list[Any]:
    return [
        match
        for match in _matches_of(party, tournament, stage_id)
        if match.state.value == 'ready'
    ]


def _matches_of(party, tournament, stage_id) -> list[Any]:
    return [
        match
        for match in match_queries.get_matches_for_tournament(
            party.id, tournament.id
        )
        if match.stage_id == stage_id
    ]


def report_win(party, tournament, match_id, admin_user):
    return _report_as_admin(
        party.id,
        tournament.id,
        match_id,
        admin_user,
        idempotency_key='qf-' + generate_token(),
        winner_slot=1,
        score={'display': '1:0'},
        admin_comment='Test',
    )


def complete_stage(party, tournament, stage_id, admin_user, *, keep=0) -> None:
    """Let slot 1 win the ready matches of the stage, until only `keep`
    matches are open."""
    for _ in range(50):
        open_count = sum(
            match.state.value != 'completed'
            for match in _matches_of(party, tournament, stage_id)
        )
        if open_count <= keep:
            return
        match = ready_matches_of(party, tournament, stage_id)[0]
        assert report_win(party, tournament, match.id, admin_user).is_ok()
    raise AssertionError('The stage did not settle.')


def match_count(stage_id) -> int:
    return len(
        db.session.scalars(
            select(DbTournamentMatch.id).filter_by(stage_id=stage_id)
        ).all()
    )


def drawn_participant_ids(stage_id) -> set[Any]:
    return set(
        db.session.scalars(
            select(DbTournamentMatchSlot.participant_id)
            .join(
                DbTournamentMatch,
                DbTournamentMatchSlot.match_id == DbTournamentMatch.id,
            )
            .filter(DbTournamentMatch.stage_id == stage_id)
            .filter(DbTournamentMatchSlot.participant_id.is_not(None))
        ).all()
    )


def set_final_settings(stage_id, **settings) -> None:
    db_stage = db.session.get(DbTournamentStage, stage_id)
    db_stage.settings_json = {**db_stage.settings_json, **settings}
    db.session.commit()
