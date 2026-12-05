"""
A builder main stage that is generated automatically after the last
preliminary result is seeded by the results of the preliminary round, not
by the seeds the participants had before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    generation_participants,
    stage_builder_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentAuditLog,
    DbTournamentParticipant,
)
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
)
from byceps.services.tournament.stage_builder_timing import StageTiming

from .service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
    NO_STAGE_TIMING,
)

from tests.helpers import generate_token


def _setup_builder_tournament(
    party, admin_user, make_user, category_maker, timing=NO_STAGE_TIMING
):
    """Build round robin groups before a single elimination main stage
    for 12 players; return the tournament and the main stage."""
    tournament = _create_solo_duel(
        party.id,
        admin_user,
        'tournament-builder-seeding-',
        'Builder Seeding',
        participant_limit=64,
        starts_at=datetime.utcnow() - timedelta(hours=6),
    )
    assert stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        StageBuilderStructure(
            generation_basis='ready',
            main_stage_type=StageType.single_elimination,
            main_stage_size=8,
            preliminary_type=StageType.round_robin_groups,
            round_robin_builder_mode='standard',
        ),
        timing,
        admin_user,
    ).is_ok()
    players = _make_users(make_user, 'BuilderSeed_', 12)
    _register_with_tickets(party.id, tournament.id, players, category_maker)

    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    main_stage = next(
        stage
        for stage in stages
        if stage.settings.get('builder_role') == 'main'
    )
    preliminary_stage = next(
        stage
        for stage in stages
        if stage.settings.get('builder_role') == 'preliminary'
    )
    return tournament, preliminary_stage, main_stage


def _assign_initial_seeds(tournament_id) -> dict:
    """Seed the participants in the order of their registration."""
    db_participants = db.session.scalars(
        select(DbTournamentParticipant)
        .filter_by(tournament_id=tournament_id)
        .order_by(DbTournamentParticipant.created_at.asc())
    ).all()
    for seed, db_participant in enumerate(db_participants, start=1):
        db_participant.seed = seed
    db.session.commit()
    return {item.id: item.seed for item in db_participants}


def _let_worse_seeds_win(party, tournament, main_stage, admin_user, seeds):
    """Complete the preliminary round; every match is won by the
    participant with the worse initial seed."""
    for _ in range(100):
        matches, slots_by_match_id = _matches_with_slots(
            party.id, tournament.id
        )
        ready_matches = [
            match
            for match in matches
            if match.state.value == 'ready' and match.stage_id != main_stage.id
        ]
        if not ready_matches:
            return

        for match in ready_matches:
            slots = slots_by_match_id[match.id]
            winner = max(slots, key=lambda slot: seeds[slot.participant_id])
            assert _admin_report(
                party.id,
                tournament.id,
                match,
                admin_user,
                winner.slot_no,
                'seeding-' + generate_token(),
            ).is_ok()

    raise AssertionError('The preliminary round did not settle.')


def _first_round_pairs(party, tournament, main_stage) -> set:
    matches, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    return {
        frozenset(slot.participant_id for slot in slots_by_match_id[match.id])
        for match in matches
        if match.stage_id == main_stage.id and match.round_no == 1
    }


def test_auto_generated_main_stage_is_seeded_by_preliminary_results(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, preliminary_stage, main_stage = _setup_builder_tournament(
        party, admin_user, make_user, make_ticket_category
    )
    initial_seeds = _assign_initial_seeds(tournament.id)
    _generate_matches(party.id, tournament.id, preliminary_stage.id, admin_user)
    _publish(party.id, tournament.id, admin_user)

    _let_worse_seeds_win(
        party, tournament, main_stage, admin_user, initial_seeds
    )

    qualifiers = generation_participants.get_stage_generation_participants(
        party.id, tournament.id, main_stage.id
    ).unwrap()
    assert len(qualifiers) == 8
    # The best of the preliminary round had the worst initial seeds.
    assert initial_seeds[qualifiers[0].id] > 8
    assert [qualifier.seed for qualifier in qualifiers] == list(range(1, 9))
    # The first of the preliminary round meets the last qualifier.
    assert frozenset({qualifiers[0].id, qualifiers[7].id}) in (
        _first_round_pairs(party, tournament, main_stage)
    )
    # The system generated the main stage, not the last reporter.
    audit_actor_ids = db.session.scalars(
        select(DbTournamentAuditLog.actor_user_id)
        .filter_by(object_id=main_stage.id)
        .filter(
            DbTournamentAuditLog.action.in_(
                ['stage_generation_seeds_set', 'matches_generated']
            )
        )
    ).all()
    assert audit_actor_ids == [None, None]


def test_auto_generated_main_stage_starts_now(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    """The main stage is scheduled from its generation on, not from the
    tournament start, which lies before the preliminary round."""
    tournament, preliminary_stage, main_stage = _setup_builder_tournament(
        party,
        admin_user,
        make_user,
        make_ticket_category,
        timing=StageTiming(
            match_duration_minutes=30,
            max_matches_per_round=None,
            break_between_rounds_minutes=None,
        ),
    )
    seeds = _assign_initial_seeds(tournament.id)
    _generate_matches(party.id, tournament.id, preliminary_stage.id, admin_user)
    _publish(party.id, tournament.id, admin_user)
    started_at = datetime.utcnow()

    _let_worse_seeds_win(party, tournament, main_stage, admin_user, seeds)

    matches, _ = _matches_with_slots(party.id, tournament.id)
    round_starts = {
        match.round_no: match.scheduled_at
        for match in matches
        if match.stage_id == main_stage.id
    }
    latest_start = datetime.utcnow() + timedelta(minutes=5)
    assert started_at < round_starts[1] <= latest_start
    assert round_starts[1].second == 0
    assert round_starts[1].minute % 5 == 0
    assert round_starts[2] == round_starts[1] + timedelta(minutes=30)


def _plan_groups_with_tie_at_the_cut(party, tournament, main_stage):
    """Per group of six: three clear leaders, then three participants that
    beat each other in a circle and are only told apart by their seeds.

    Return the strength order per group and the initial seeds.
    """
    matches, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    participant_ids_by_stage_id: dict = {}
    for match in matches:
        if match.stage_id == main_stage.id:
            continue
        participant_ids_by_stage_id.setdefault(match.stage_id, set()).update(
            slot.participant_id for slot in slots_by_match_id[match.id]
        )

    groups = [
        sorted(participant_ids, key=str)
        for _, participant_ids in sorted(
            participant_ids_by_stage_id.items(), key=lambda item: str(item[0])
        )
    ]
    seeds = {}
    for group_index, group in enumerate(groups):
        assert len(group) == 6
        for index, participant_id in enumerate(group):
            seeds[participant_id] = (
                3 * group_index + index - 2
                if index >= 3
                else 7 + 3 * group_index + index
            )
    return groups, seeds


def _winner_of(group, participant_ids):
    first, second = sorted(group.index(item) for item in participant_ids)
    if first < 3 or (first, second) != (3, 5):
        return group[first]
    return group[second]


def _play_groups(party, tournament, main_stage, admin_user, groups) -> None:
    for _ in range(100):
        matches, slots_by_match_id = _matches_with_slots(
            party.id, tournament.id
        )
        ready_matches = [
            match
            for match in matches
            if match.state.value == 'ready' and match.stage_id != main_stage.id
        ]
        if not ready_matches:
            return

        for match in ready_matches:
            slots = slots_by_match_id[match.id]
            participant_ids = {slot.participant_id for slot in slots}
            group = next(
                item for item in groups if participant_ids <= set(item)
            )
            winner_id = _winner_of(group, participant_ids)
            winner = next(
                slot for slot in slots if slot.participant_id == winner_id
            )
            assert _admin_report(
                party.id,
                tournament.id,
                match,
                admin_user,
                winner.slot_no,
                'seeding-' + generate_token(),
            ).is_ok()

    raise AssertionError('The preliminary round did not settle.')


def test_seeding_the_main_stage_does_not_change_who_qualified(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, preliminary_stage, main_stage = _setup_builder_tournament(
        party, admin_user, make_user, make_ticket_category
    )
    _generate_matches(party.id, tournament.id, preliminary_stage.id, admin_user)
    _publish(party.id, tournament.id, admin_user)
    groups, seeds = _plan_groups_with_tie_at_the_cut(
        party, tournament, main_stage
    )
    for db_participant in db.session.scalars(
        select(DbTournamentParticipant).filter_by(tournament_id=tournament.id)
    ):
        db_participant.seed = seeds[db_participant.id]
    db.session.commit()

    _play_groups(party, tournament, main_stage, admin_user, groups)

    # Of the three tied participants, the one with the best seed is fourth.
    expected_qualifier_ids = {
        participant_id for group in groups for participant_id in group[:4]
    }
    main_stage_participant_ids = {
        participant_id
        for pair in _first_round_pairs(party, tournament, main_stage)
        for participant_id in pair
    }
    assert main_stage_participant_ids == expected_qualifier_ids
    # No seed is taken twice.
    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    assert sorted(item.seed for item in participants) == list(range(1, 13))
