"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    stage_builder_service,
    stage_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageBuilderStructure,
    StageType,
    TournamentMode,
)

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _create_tournament,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _register_with_tickets,
    NO_STAGE_TIMING,
)


def _setup_round_robin_stage(party, admin_user, labels, settings):
    """Create a solo duel with a round robin groups stage; `labels` is
    (slug prefix, title, stage name)."""
    slug_prefix, title, stage_name = labels
    tournament = _create_solo_duel(party.id, admin_user, slug_prefix, title)
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.round_robin_groups,
        stage_name,
        settings,
    )
    return tournament, stage


def _stage_matches(tournament_id, stage_id):
    return db.session.scalars(
        select(DbTournamentMatch)
        .filter_by(tournament_id=tournament_id, stage_id=stage_id)
        .order_by(
            DbTournamentMatch.round_no.asc(),
            DbTournamentMatch.match_no.asc(),
        )
    ).all()


def test_round_robin_groups_stage_generates_matches(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, stage = _setup_round_robin_stage(
        party,
        admin_user,
        (
            'tournament-round-robin-groups-',
            'NS Round Robin Groups',
            'Groups Stage',
        ),
        {'group_size': 4, 'round_count': 2},
    )

    participants = _make_users(make_user, 'NS_RRG_', 6)
    _register_with_tickets(
        party.id, tournament.id, participants, make_ticket_category
    )

    assert _generate_matches(party.id, tournament.id, stage.id, admin_user)


def _count_matches_and_byes(db_matches):
    """Return the match count by round number and the number of byes."""
    match_count_by_round_no = {}
    bye_match_count = 0
    for db_match in db_matches:
        match_count_by_round_no[db_match.round_no] = (
            match_count_by_round_no.get(db_match.round_no, 0) + 1
        )
        db_slots = db.session.scalars(
            select(DbTournamentMatchSlot)
            .filter_by(match_id=db_match.id)
            .order_by(DbTournamentMatchSlot.slot_no.asc())
        ).all()
        filled_slots = [
            slot for slot in db_slots if slot.participant_id is not None
        ]
        if len(filled_slots) == 1:
            bye_match_count += 1
    return match_count_by_round_no, bye_match_count


def test_round_robin_groups_with_odd_group_size_generates_bye_matches(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, stage = _setup_round_robin_stage(
        party,
        admin_user,
        (
            'tournament-round-robin-groups-byes-',
            'NS Round Robin Groups Byes',
            'Odd Groups Stage',
        ),
        {'group_count': 1},
    )

    participants = _make_users(make_user, 'NS_RRG_BYE_', 5)
    _register_with_tickets(
        party.id, tournament.id, participants, make_ticket_category
    )

    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    db_matches = _stage_matches(tournament.id, stage.id)
    assert len(db_matches) == 15
    assert sorted({match.round_no for match in db_matches}) == [1, 2, 3, 4, 5]

    match_count_by_round_no, bye_match_count = _count_matches_and_byes(
        db_matches
    )
    assert match_count_by_round_no == {1: 3, 2: 3, 3: 3, 4: 3, 5: 3}
    assert bye_match_count == 5


def _setup_builder_round_robin(
    party, admin_user, labels, make_user, make_ticket_category
):
    """Build a stage plan (round robin groups before a double elimination
    main stage) and register 36 players; `labels` is (slug prefix, title,
    screen name prefix).  Return the tournament and its stages."""
    slug_prefix, title, screen_name_prefix = labels
    tournament = _create_solo_duel(
        party.id, admin_user, slug_prefix, title, participant_limit=64
    )

    build_result = stage_builder_service.build_stage_builder_plan(
        party.id,
        tournament.id,
        StageBuilderStructure(
            generation_basis='ready',
            main_stage_type=StageType.double_elimination,
            main_stage_size=16,
            preliminary_type=StageType.round_robin_groups,
            round_robin_builder_mode='standard',
        ),
        NO_STAGE_TIMING,
        admin_user,
    )
    assert build_result.is_ok()

    participants = _make_users(make_user, screen_name_prefix, 36)
    _register_with_tickets(
        party.id, tournament.id, participants, make_ticket_category
    )

    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    return tournament, stages


def _stage_with_role(stages, builder_role):
    return next(
        stage
        for stage in stages
        if (stage.settings or {}).get('builder_role') == builder_role
    )


def test_builder_round_robin_group_stage_is_not_split_again_after_materialization(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, stages = _setup_builder_round_robin(
        party,
        admin_user,
        (
            'tournament-builder-rr-materialized-',
            'NS Builder RR Materialized',
            'NS_BUILDER_RR_',
        ),
        make_user,
        make_ticket_category,
    )
    preliminary_stage = _stage_with_role(stages, 'preliminary')

    _generate_matches(party.id, tournament.id, preliminary_stage.id, admin_user)

    stages_after_materialization = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    group_a_stage = next(
        stage
        for stage in stages_after_materialization
        if (stage.settings or {}).get('builder_role') == 'preliminary_group'
        and (stage.settings or {}).get('builder_group_label') == 'A'
    )
    assert group_a_stage.settings.get('group_count') == 1

    db_matches = _stage_matches(tournament.id, group_a_stage.id)
    assert len(db_matches) == 15
    assert sorted({match.round_no for match in db_matches}) == [1, 2, 3, 4, 5]


def test_deleting_builder_round_robin_container_deletes_generated_groups(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, stages = _setup_builder_round_robin(
        party,
        admin_user,
        (
            'tournament-builder-rr-delete-',
            'NS Builder RR Delete',
            'NS_BUILDER_DELETE_',
        ),
        make_user,
        make_ticket_category,
    )
    preliminary_stage = _stage_with_role(stages, 'preliminary')
    main_stage = _stage_with_role(stages, 'main')

    _generate_matches(party.id, tournament.id, preliminary_stage.id, admin_user)

    delete_stage_result = stage_service.delete_stage(
        party.id,
        tournament.id,
        preliminary_stage.id,
        admin_user,
    )
    assert delete_stage_result.is_ok()

    remaining_stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    assert all(
        (stage.settings or {}).get('builder_role') != 'preliminary_group'
        for stage in remaining_stages
    )

    updated_main_stage = next(
        stage for stage in remaining_stages if stage.id == main_stage.id
    )
    assert (
        updated_main_stage.settings.get('participant_source_mode')
        == 'tournament'
    )
    assert 'builder_preliminary_stage_id' not in updated_main_stage.settings
    assert 'qualifier_source_stage_ids' not in updated_main_stage.settings


def _filled_slot_counts(matches, slots_by_match_id) -> list[int]:
    return [
        len(
            [
                slot
                for slot in slots_by_match_id[match.id]
                if slot.participant_id is not None
            ]
        )
        for match in matches
    ]


def test_ffa_single_elimination_stage_generates_knockout_matches(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_tournament(
        party.id,
        admin_user,
        'tournament-ffa-knockout-',
        title='NS FFA Knockout',
        mode=TournamentMode.ffa,
        registration_mode=RegistrationMode.solo,
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.ffa_single_elimination,
        'FFA Knockout Stage',
        {'max_players_per_match': 4},
    )

    participants = _make_users(make_user, 'NS_FFAK_', 9)
    _register_with_tickets(
        party.id, tournament.id, participants, make_ticket_category
    )

    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    matches, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    assert matches
    assert max(match.round_no for match in matches) >= 2

    round1_matches = [match for match in matches if match.round_no == 1]
    round1_player_counts = _filled_slot_counts(
        round1_matches, slots_by_match_id
    )
    # Players are distributed evenly over the first round (9 players with at
    # most 4 per match -> 3+3+3), so there is no single-player match.
    assert sum(round1_player_counts) == 9
    assert max(round1_player_counts) <= 4
    assert max(round1_player_counts) - min(round1_player_counts) <= 1
    assert 1 not in round1_player_counts
