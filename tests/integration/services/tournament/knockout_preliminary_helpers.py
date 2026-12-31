"""
A tournament planned with a knockout preliminary round, its players and
the played round, for the tests of the knockout preliminary round.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    match_queries,
    stage_builder_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import DbTournamentParticipant
from byceps.services.tournament.knockout_preliminary.template import (
    to_settings,
)
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
)

from .service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    NO_STAGE_TIMING,
)

from tests.helpers import generate_token


@dataclass(kw_only=True)
class KnockoutSetup:
    tournament: object
    preliminary: object
    main: object
    seeds: dict = field(default_factory=dict)


def plan_knockout_tournament(
    party,
    admin_user,
    players,
    make_ticket_category,
    *,
    main_size: int,
    mode: str,
    main_type: StageType = StageType.single_elimination,
) -> KnockoutSetup:
    """Plan a knockout preliminary round before a main stage and
    register the users (seeded in this order)."""
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-ko-prelim-',
        'KO Vorrunde',
        participant_limit=max(len(players), main_size),
        starts_at=datetime.utcnow() - timedelta(hours=6),
    )
    plan_result = stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        StageBuilderStructure(
            main_stage_type=main_type,
            main_stage_size=main_size,
            preliminary_type=StageType.single_elimination,
            preliminary_settings=to_settings(mode, main_size),
        ),
        NO_STAGE_TIMING,
        admin_user,
    )
    assert plan_result.is_ok(), plan_result
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    return KnockoutSetup(
        tournament=tournament,
        preliminary=_stage_with_role(stages, 'preliminary'),
        main=_stage_with_role(stages, 'main'),
        seeds=_seed_in_registration_order(tournament.id),
    )


def make_players(make_user, count: int):
    return _make_users(make_user, 'KoPre_', count)


def _stage_with_role(stages, role: str):
    return next(
        stage for stage in stages if stage.settings.get('builder_role') == role
    )


def _seed_in_registration_order(tournament_id) -> dict:
    db_participants = db.session.scalars(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentParticipant.created_at.asc())
    ).all()
    for seed, db_participant in enumerate(db_participants, start=1):
        db_participant.seed = seed
    db.session.commit()
    return {item.id: item.seed for item in db_participants}


def start_preliminary(party, admin_user, setup: KnockoutSetup):
    _generate_matches(
        party.id, setup.tournament.id, setup.preliminary.id, admin_user
    )
    _publish(party.id, setup.tournament.id, admin_user)


def winner_slot_of(match) -> int:
    """Upsets and favourites mixed: the slot depends on the match."""
    return 1 + (match.match_no * 7 % 3) % 2


def ready_matches_of(party, setup: KnockoutSetup, stage_id) -> list:
    return [
        match
        for match in match_queries.get_matches_for_tournament(
            party.id, setup.tournament.id
        )
        if match.stage_id == stage_id and match.state.value == 'ready'
    ]


def play_preliminary(
    party, admin_user, setup: KnockoutSetup, *, keep_last: int = 0
) -> list:
    """Report the preliminary matches as they get ready, all but the last
    `keep_last`; return those (ready, not reported)."""
    for _ in range(200):
        open_matches = _open_matches_of(party, setup)
        ready = [m for m in open_matches if m.state.value == 'ready']
        to_report = ready[: max(len(open_matches) - keep_last, 0)]
        if not to_report:
            assert len(ready) == len(open_matches) == keep_last
            return ready
        for match in to_report:
            report(party, admin_user, setup, match)
    raise AssertionError('The preliminary round did not settle.')


def _open_matches_of(party, setup: KnockoutSetup) -> list:
    return [
        match
        for match in match_queries.get_matches_for_tournament(
            party.id, setup.tournament.id
        )
        if match.stage_id == setup.preliminary.id
        and match.state.value != 'completed'
    ]


def report(party, admin_user, setup: KnockoutSetup, match):
    result = _admin_report(
        party.id,
        setup.tournament.id,
        match,
        admin_user,
        winner_slot_of(match),
        'ko-prelim-' + generate_token(),
    )
    assert result.is_ok(), result
    return result


def stage_participant_ids(party, setup: KnockoutSetup, stage_id) -> set:
    matches = [
        match
        for match in match_queries.get_matches_for_tournament(
            party.id, setup.tournament.id
        )
        if match.stage_id == stage_id
    ]
    slots_by_match_id = match_queries.get_match_slots(
        {match.id for match in matches}
    )
    return {
        slot.participant_id
        for slots in slots_by_match_id.values()
        for slot in slots
        if slot.participant_id
    }
