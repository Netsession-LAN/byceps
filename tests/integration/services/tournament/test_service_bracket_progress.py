"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from collections import defaultdict

import pytest
from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament import (
    double_grand_final,
    match_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchResult,
)
from byceps.services.tournament.models import (
    StageType,
)

from .service_test_helpers import (
    _admin_report,
    _complete_ready_matches,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_users,
    _register_with_tickets,
    _report_as_admin,
)

from tests.helpers import generate_token


def _setup_live_bracket(party, admin_user, players, make_ticket_category, spec):
    """Create a solo duel with one stage, register the players, publish
    the tournament and generate the matches.

    `spec` is (slug prefix, title, stage type, stage name, settings).
    """
    slug_prefix, title, stage_type, stage_name, settings = spec
    tournament = _create_solo_duel(party.id, admin_user, slug_prefix, title)
    stage = _create_stage(
        party.id, tournament.id, admin_user, stage_type, stage_name, settings
    )
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament


def _find_grand_finals(matches, slots_by_match_id):
    """Return grand final #1 and #2 (the reset match) of the bracket."""
    source_match_id_by_slot_id = {
        slot.id: slot.match_id
        for slots in slots_by_match_id.values()
        for slot in slots
    }
    for match in matches:
        slots = slots_by_match_id.get(match.id, [])
        if len(slots) < 2:
            continue
        if any(slot.source_match_slot_id is None for slot in slots):
            continue
        source_slot_ids = {slot.source_match_slot_id for slot in slots}
        outcomes = {slot.source_outcome.value for slot in slots}
        if len(source_slot_ids) == 1 and outcomes == {'winner', 'loser'}:
            source_slot_id = next(iter(source_slot_ids))
            source_match_id = source_match_id_by_slot_id[source_slot_id]
            grand_final_1 = next(
                current_match
                for current_match in matches
                if current_match.id == source_match_id
            )
            return grand_final_1, match
    return None, None


def _play_until_grand_final(
    tournament, admin_user, grand_final_1, grand_final_2
):
    # Play the bracket up to the grand final, so that grand final #1 has its
    # actual participants (winner bracket side in slot 1).
    _complete_ready_matches(
        tournament.party_id,
        tournament.id,
        admin_user,
        excluded_match_ids={grand_final_1.id, grand_final_2.id},
    )
    db_grand_final_1 = db.session.get(DbTournamentMatch, grand_final_1.id)
    assert db_grand_final_1.state == 'ready'


def _assert_reset_match_skipped(grand_final_2_id):
    db_grand_final_2 = db.session.get(DbTournamentMatch, grand_final_2_id)
    assert db_grand_final_2 is not None
    assert db_grand_final_2.state == 'completed'

    db_grand_final_2_result = db.session.scalar(
        select(DbTournamentMatchResult).filter_by(match_id=grand_final_2_id)
    )
    assert db_grand_final_2_result is not None
    assert db_grand_final_2_result.winner_slot is None
    assert (
        db_grand_final_2_result.score_json.get('grand_final_reset_skipped')
        is True
    )


def _assert_reset_match_report_blocked(
    tournament, admin_user, grand_final_2_id
):
    blocked_report_result = _report_as_admin(
        tournament.party_id,
        tournament.id,
        grand_final_2_id,
        admin_user,
        idempotency_key='de-double-gf-2-' + generate_token(),
        winner_slot=1,
        score={'display': '2:1'},
        admin_comment='Should be blocked',
    )
    assert blocked_report_result.is_err()
    assert 'entfällt' in blocked_report_result.unwrap_err().lower()


def test_double_elimination_with_double_grand_final_skips_reset_match_if_not_needed(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    participants = [user, *_make_users(make_user, 'NS_DEDG_', 7)]
    tournament = _setup_live_bracket(
        party,
        admin_user,
        participants,
        make_ticket_category,
        (
            'tournament-dedg-',
            'NS Double Elim + Double GF',
            StageType.double_elimination_double_grand_final,
            'Double Elimination + Double GF',
            {},
        ),
    )

    matches, slots_by_match_id = _matches_with_slots(party.id, tournament.id)
    grand_final_1, grand_final_2 = _find_grand_finals(
        matches, slots_by_match_id
    )
    assert grand_final_1 is not None
    assert grand_final_2 is not None

    _play_until_grand_final(
        tournament, admin_user, grand_final_1, grand_final_2
    )

    report_result = _report_as_admin(
        party.id,
        tournament.id,
        grand_final_1.id,
        admin_user,
        idempotency_key='de-double-gf-1-' + generate_token(),
        winner_slot=1,
        score={'display': '2:0'},
        admin_comment='GF #1 winner is WB side',
    )
    assert report_result.is_ok()

    _assert_reset_match_skipped(grand_final_2.id)
    _assert_reset_match_report_blocked(tournament, admin_user, grand_final_2.id)


def _count_wins_and_losses(matches, slots_by_match_id):
    """Return wins and losses by participant ID (a bye counts as win)."""
    results = double_grand_final.get_match_results({m.id for m in matches})
    wins, losses = defaultdict(int), defaultdict(int)
    for match in matches:
        slots = slots_by_match_id[match.id]
        winner_slot = (
            results[match.id].winner_slot if match.id in results else None
        )
        for slot in slots:
            if slot.participant_id is None:
                continue
            if (
                slot.slot_no == winner_slot
                or len([s for s in slots if s.participant_id]) == 1
            ):
                wins[slot.participant_id] += 1
            else:
                losses[slot.participant_id] += 1
    return wins, losses


@pytest.mark.parametrize(
    ('player_count', 'round_count'),
    [(4, 3), (5, 3), (6, 3), (9, 3), (10, 3), (8, 5), (10, 5)],
)
def test_swiss_stage_advances_through_all_rounds(
    admin_app,
    party,
    admin_user,
    make_user,
    make_ticket_category,
    player_count,
    round_count,
):
    """Every player plays until reaching the win or loss threshold, and no
    placeholder match stays empty (follow-up rounds used to be created with
    an estimated number of matches; 6 players got stuck in round 2)."""
    tournament = _setup_live_bracket(
        party,
        admin_user,
        _make_users(make_user, 'NS_SwissFlow_', player_count),
        make_ticket_category,
        (
            'tournament-swiss-flow-',
            'NS Swiss Flow',
            StageType.swiss,
            'Swiss',
            {'round_count': round_count},
        ),
    )

    # Used to fail with a NameError when seeding round 2.
    _complete_ready_matches(
        party.id, tournament.id, admin_user, excluded_match_ids=set()
    )

    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    assert max(match.round_no for match in matches) == round_count
    assert all(match.state.value == 'completed' for match in matches)

    slots_by_match_id = match_queries.get_match_slots({m.id for m in matches})
    assert all(
        any(slot.participant_id for slot in slots_by_match_id[m.id])
        for m in matches
    ), 'empty placeholder match left over'

    threshold = (round_count + 1) // 2
    wins, losses = _count_wins_and_losses(matches, slots_by_match_id)
    participant_ids = {
        s.participant_id
        for ss in slots_by_match_id.values()
        for s in ss
        if s.participant_id
    }
    assert len(participant_ids) == player_count
    assert all(
        max(wins[pid], losses[pid]) == threshold for pid in participant_ids
    ), 'a player stopped playing before reaching the threshold'


@pytest.mark.parametrize(
    ('stage_type', 'grand_final_winner_slot', 'expected_states'),
    [
        # Loser of match 1 wins the grand final: in the double grand final
        # variant the reset match has to be played.
        (StageType.double_elimination, 2, ['completed', 'completed']),
        (
            StageType.double_elimination_double_grand_final,
            2,
            ['completed', 'completed', 'ready'],
        ),
        # Winner of match 1 wins again: reset match is skipped.
        (
            StageType.double_elimination_double_grand_final,
            1,
            ['completed', 'completed', 'completed'],
        ),
    ],
)
def test_double_elimination_with_two_participants_gives_second_chance(
    admin_app,
    party,
    admin_user,
    make_ticketed_user,
    stage_type,
    grand_final_winner_slot,
    expected_states,
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-de-two-', 'NS DE Two'
    )
    stage = _create_stage(party.id, tournament.id, admin_user, stage_type, 'DE')
    players = [make_ticketed_user('NS_DETwo_') for _ in range(2)]
    _register_users(party.id, tournament.id, players)
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)

    def matches():
        return sorted(
            match_queries.get_matches_for_tournament(party.id, tournament.id),
            key=lambda match: match.match_no,
        )

    for match, winner_slot in zip(
        matches()[:2], (1, grand_final_winner_slot), strict=True
    ):
        assert _report_as_admin(
            party.id,
            tournament.id,
            match.id,
            admin_user,
            idempotency_key='de-two-' + generate_token(),
            winner_slot=winner_slot,
            score={'display': '1:0'},
            admin_comment='Test',
        ).is_ok()

    assert [match.state.value for match in matches()] == expected_states


def test_swiss_winner_change_repairs_the_next_round(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _setup_live_bracket(
        party,
        admin_user,
        _make_users(make_user, 'NS_SwissFix_', 4),
        make_ticket_category,
        (
            'tournament-swiss-fix-',
            'NS Swiss Fix',
            StageType.swiss,
            'Swiss',
            {'round_count': 3},
        ),
    )

    def matches_of_round(round_no):
        return sorted(
            (
                m
                for m in match_queries.get_matches_for_tournament(
                    party.id, tournament.id
                )
                if m.round_no == round_no
            ),
            key=lambda m: m.match_no,
        )

    def players(match):
        slots = match_queries.get_match_slots({match.id})[match.id]
        return [
            s.participant_id for s in sorted(slots, key=lambda s: s.slot_no)
        ]

    p = party.id, tournament.id
    round1 = matches_of_round(1)
    for index, match in enumerate(round1):
        assert _admin_report(*p, match, admin_user, 1, f'r1-{index}').is_ok()

    # Correct match 1 of round 1: slot 2 won instead.
    assert _admin_report(*p, round1[0], admin_user, 2, 'fix').is_ok()

    new_winners = {players(round1[0])[1], players(round1[1])[0]}
    round2_pairings = [set(players(m)) for m in matches_of_round(2)]
    assert new_winners in round2_pairings

    # Once round 2 is played, the winner of round 1 is fixed.
    round2 = matches_of_round(2)
    assert _admin_report(*p, round2[0], admin_user, 1, 'r2').is_ok()
    blocked = _admin_report(*p, round1[0], admin_user, 1, 'fix-again')
    assert blocked.is_err()
