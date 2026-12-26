"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    match_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import (
    StageType,
)

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)

from tests.helpers import generate_token


def _setup_generated_bracket(
    party, admin_user, participants, make_ticket_category, labels
):
    """Create a solo duel with one stage, register the participants and
    generate the matches.

    `labels` is (slug prefix, title, stage type, stage name).
    """
    slug_prefix, title, stage_type, stage_name = labels
    tournament = _create_solo_duel(party.id, admin_user, slug_prefix, title)
    stage = _create_stage(
        party.id, tournament.id, admin_user, stage_type, stage_name
    )
    _register_with_tickets(
        party.id, tournament.id, participants, make_ticket_category
    )
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament


def _filled_slot_count(slots) -> int:
    return len([slot for slot in slots if slot.participant_id is not None])


def _has_loser_feed(slots) -> bool:
    return any(
        slot.source_outcome.value == 'loser'
        for slot in slots
        if slot.source_match_slot_id is not None
    )


def test_single_elimination_with_5_participants_handles_byes_fairly(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    participants = [user, *_make_users(make_user, 'NS_Bye_', 4)]
    tournament = _setup_generated_bracket(
        party,
        admin_user,
        participants,
        make_ticket_category,
        (
            'tournament-bye-',
            'NS Bye Demo',
            StageType.single_elimination,
            'Main Bracket',
        ),
    )

    matches, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    assert matches

    round1_matches = [match for match in matches if match.round_no == 1]
    assert len(round1_matches) == 4
    assert all(
        any(
            slot.participant_id is not None
            for slot in slots_by_match_id[match.id]
        )
        for match in round1_matches
    )

    final_round_no = max(match.round_no for match in matches)
    final_round_matches = [
        match for match in matches if match.round_no == final_round_no
    ]
    assert len(final_round_matches) == 2
    main_final_matches = [
        match
        for match in final_round_matches
        if not _has_loser_feed(slots_by_match_id[match.id])
    ]
    assert len(main_final_matches) == 1
    final_slots = slots_by_match_id[main_final_matches[0].id]
    assert all(slot.participant_id is None for slot in final_slots)


def test_double_elimination_generation_creates_wb_and_lb_paths(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    participants = [user, *_make_users(make_user, 'NS_DE_', 7)]
    tournament = _setup_generated_bracket(
        party,
        admin_user,
        participants,
        make_ticket_category,
        (
            'tournament-de-',
            'NS Double Elim Demo',
            StageType.double_elimination,
            'Double Elimination',
        ),
    )

    matches, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    assert matches
    assert any(_has_loser_feed(slots) for slots in slots_by_match_id.values())
    max_round_no = max(match.round_no for match in matches)
    assert (
        len([match for match in matches if match.round_no == max_round_no]) == 1
    )


def _empty_match_ids(match_ids) -> set:
    db_results = db.session.scalars(
        select(DbTournamentMatchResult).filter(
            DbTournamentMatchResult.match_id.in_(match_ids)
        )
    ).all()
    return {
        result.match_id
        for result in db_results
        if result.winner_slot is None
        and result.score_json.get('empty_match') is True
    }


def _completed_match_ids(match_ids) -> set:
    return {
        db_match.id
        for db_match in db.session.scalars(
            select(DbTournamentMatch).filter(
                DbTournamentMatch.id.in_(match_ids)
            )
        ).all()
        if db_match.state == 'completed'
    }


def _slots_fed_by(match_ids, source_match_ids) -> list:
    """Return the slots of `match_ids` that are fed by `source_match_ids`."""
    db_slots = db.session.scalars(
        select(DbTournamentMatchSlot).filter(
            DbTournamentMatchSlot.match_id.in_(match_ids)
        )
    ).all()
    source_match_id_by_slot_id = {
        db_slot.id: db_slot.match_id for db_slot in db_slots
    }
    return [
        db_slot
        for db_slot in db_slots
        if db_slot.source_match_slot_id is not None
        and source_match_id_by_slot_id.get(db_slot.source_match_slot_id)
        in source_match_ids
    ]


def test_double_elimination_with_5_participants_propagates_loser_bye_paths(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    participants = [user, *_make_users(make_user, 'NS_DE5_', 4)]
    tournament = _setup_generated_bracket(
        party,
        admin_user,
        participants,
        make_ticket_category,
        (
            'tournament-de5-',
            'NS Double Elim 5 Demo',
            StageType.double_elimination,
            'Double Elimination',
        ),
    )

    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    match_ids = {match.id for match in matches}

    # LB branches that are fed only by byes should auto-complete as empty
    # matches so their downstream path is no longer blocked.
    empty_match_ids = _empty_match_ids(match_ids)
    assert empty_match_ids

    completed_match_ids = _completed_match_ids(empty_match_ids)
    assert completed_match_ids == empty_match_ids

    downstream_slots_from_empty_matches = _slots_fed_by(
        match_ids, empty_match_ids
    )
    assert downstream_slots_from_empty_matches
    assert all(
        db_slot.participant_id is None
        for db_slot in downstream_slots_from_empty_matches
    )


def _find_full_wb_match(tournament):
    """Return the first round 1 match with two participants and the ID of
    the loser bracket match its loser drops into."""
    matches, slots_by_match_id = _matches_with_slots(
        tournament.party_id, tournament.id
    )
    round1_matches = sorted(
        [match for match in matches if match.round_no == 1],
        key=lambda match: match.match_no,
    )
    assert round1_matches

    wb_match = next(
        (
            match
            for match in round1_matches
            if _filled_slot_count(slots_by_match_id[match.id]) == 2
        ),
        None,
    )
    assert wb_match is not None

    db_source_slot = db.session.scalar(
        select(DbTournamentMatchSlot).filter_by(match_id=wb_match.id, slot_no=1)
    )
    assert db_source_slot is not None

    db_loser_slot = db.session.scalar(
        select(DbTournamentMatchSlot).filter_by(
            source_match_slot_id=db_source_slot.id,
            source_outcome='loser',
        )
    )
    assert db_loser_slot is not None

    return wb_match, slots_by_match_id[wb_match.id], db_loser_slot.match_id


def _assert_lb_match_completed_by_bye(lb_match_id, loser_participant_id):
    db_lb_match = db.session.get(DbTournamentMatch, lb_match_id)
    assert db_lb_match is not None
    assert db_lb_match.state == 'completed'

    db_lb_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter_by(match_id=lb_match_id)
        .order_by(DbTournamentMatchSlot.slot_no.asc())
    ).all()
    lb_filled_slots = [
        db_slot for db_slot in db_lb_slots if db_slot.participant_id is not None
    ]
    assert len(lb_filled_slots) == 1
    assert lb_filled_slots[0].participant_id == loser_participant_id

    db_lb_result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=lb_match_id)
    )
    assert db_lb_result is not None
    assert db_lb_result.winner_slot == lb_filled_slots[0].slot_no


def test_double_elimination_advances_loser_path_after_wb_result_with_bye(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    participants = [user, *_make_users(make_user, 'NS_DE5R_', 4)]
    tournament = _setup_generated_bracket(
        party,
        admin_user,
        participants,
        make_ticket_category,
        (
            'tournament-de5r-',
            'NS Double Elim 5 Report Demo',
            StageType.double_elimination,
            'Double Elimination',
        ),
    )

    # Results are entered while the tournament runs.
    _publish(party.id, tournament.id, admin_user)
    wb_match, wb_slots, lb_match_id = _find_full_wb_match(tournament)
    winner_slot = wb_slots[0].slot_no
    winner_participant_id = wb_slots[0].participant_id
    loser_participant_id = wb_slots[1].participant_id
    assert winner_participant_id is not None
    assert loser_participant_id is not None

    report_result = _report_as_admin(
        party.id,
        tournament.id,
        wb_match.id,
        admin_user,
        idempotency_key='de-bye-report-' + generate_token(),
        winner_slot=winner_slot,
        score={'display': '1:0'},
        admin_comment='Auto test',
    )
    assert report_result.is_ok()

    _assert_lb_match_completed_by_bye(lb_match_id, loser_participant_id)
