"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime

from byceps.services.tournament import (
    match_dispute,
    match_queries,
    match_schedule,
    participant_admin_service,
    result_service,
    tournament_queries,
)
from byceps.services.tournament.models import (
    ParticipantDisqualification,
    ParticipantStatus,
    RegistrationMode,
    StageType,
    TournamentMode,
)

from .service_test_helpers import (
    _admin_report,
    _create_solo_duel,
    _create_stage,
    _create_tournament,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_admin,
    _report_as_player,
)

from tests.helpers import generate_token


def test_duel_happy_path_with_idempotent_result_report(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_Challenger_' + generate_token())

    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-duel-', 'NS Duel Demo'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )

    _register_with_tickets(
        party.id, tournament.id, [user, challenger], make_ticket_category
    )

    # Players may only report results while the tournament is live.
    _publish(party.id, tournament.id, admin_user)

    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    assert matches
    match = matches[0]

    def report():
        return _report_as_player(
            party.id,
            tournament.id,
            match.id,
            user,
            idempotency_key='idem-key-1',
            winner_slot=1,
            score={'map1': '1:0'},
        )

    report1 = report()
    assert report1.is_ok()
    result1 = report1.unwrap()

    report2 = report()
    assert report2.is_ok()
    result2 = report2.unwrap()

    assert result1.id == result2.id


def test_ffa_requires_admin_to_finalize_results(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_FFA_' + generate_token())

    tournament = _create_tournament(
        party.id,
        admin_user,
        'tournament-ffa-',
        title='NS FFA Demo',
        mode=TournamentMode.ffa,
        registration_mode=RegistrationMode.solo,
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.ffa_simple,
        'FFA Stage',
        {'max_players_per_match': 8},
    )

    _register_with_tickets(
        party.id, tournament.id, [user, challenger], make_ticket_category
    )

    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]
    # Results are entered while the tournament runs.
    _publish(party.id, tournament.id, admin_user)

    user_report = _report_as_player(
        party.id,
        tournament.id,
        match.id,
        user,
        idempotency_key='ffa-user-key',
        winner_slot=1,
    )
    assert user_report.is_err()

    admin_report = _report_as_admin(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key='ffa-admin-key',
        winner_slot=1,
        admin_comment='Finalized by referee.',
    )
    assert admin_report.is_ok()


def _create_admin_ops_match(party, admin_user, players, make_ticket_category):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-admin-', 'NS Admin Ops Demo'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]
    # Matches are decided while the tournament runs.
    _publish(party.id, tournament.id, admin_user)
    return tournament, match


def _reschedule_dispute_and_walkover(party, tournament, match, admin_user):
    reschedule_result = match_schedule.reschedule_match(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        match_schedule.MatchReschedule(
            scheduled_at=tournament.starts_at or datetime.utcnow(),
            comment='Schedule update',
        ),
    )
    assert reschedule_result.is_ok()

    dispute_result = match_dispute.open_match_dispute(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        match_dispute.MatchDispute(
            reason_code='rule_violation',
            comment='Need admin review.',
        ),
    )
    assert dispute_result.is_ok()

    walkover_result = result_service.apply_walkover_result(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        result_service.WalkoverSubmission(
            winner_slot=1,
            idempotency_key='walkover-key-1',
            comment='No-show after grace period.',
        ),
    )
    assert walkover_result.is_ok()


def test_admin_match_operations_and_participant_disqualification(
    admin_app, party, admin_user, user, make_user, make_ticket_category
):
    challenger = make_user('NS_AdminOps_' + generate_token())
    tournament, match = _create_admin_ops_match(
        party, admin_user, [user, challenger], make_ticket_category
    )

    _reschedule_dispute_and_walkover(party, tournament, match, admin_user)

    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    target = next(p for p in participants if p.user_id == challenger.id)

    dq_result = participant_admin_service.disqualify_participant(
        party.id,
        tournament.id,
        target.id,
        admin_user,
        ParticipantDisqualification(
            reason_code='cheating', comment='Confirmed violation.'
        ),
    )
    assert dq_result.is_ok()
    assert dq_result.unwrap().status == ParticipantStatus.dropped


def test_player_cannot_report_in_admin_only_stage(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-admin-only-', 'NS Admin Only'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main',
        {'result_report_mode': 'admin_only'},
    )
    players = _make_users(make_user, 'NS_AdminOnly_', 2)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    match = _generate_matches(party.id, tournament.id, stage.id, admin_user)[0]

    player_result = _report_as_player(
        party.id,
        tournament.id,
        match.id,
        players[0],
        idempotency_key='admin-only-player-' + generate_token(),
        winner_slot=1,
        score={'display': '1:0'},
    )
    assert player_result.is_err()
    assert 'nur Admins' in player_result.unwrap_err()

    admin_result = _report_as_admin(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key='admin-only-admin-' + generate_token(),
        winner_slot=1,
        score={'display': '1:0'},
        admin_comment='Admin enters result.',
    )
    assert admin_result.is_ok()


def _create_correction_bracket(
    party, admin_user, make_user, make_ticket_category
):
    """Single elimination with 4 players and generated matches."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-correct-', 'NS Correct'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'SE',
        {'include_consolation_final': False},
    )
    players = _make_users(make_user, 'NS_Correct_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, stage.id, admin_user)
    return tournament


def test_admin_cannot_change_winner_once_following_match_is_played(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament = _create_correction_bracket(
        party, admin_user, make_user, make_ticket_category
    )

    def match(no):
        return next(
            m
            for m in match_queries.get_matches_for_tournament(
                party.id, tournament.id
            )
            if m.match_no == no
        )

    def slot_participants(no):
        slots = match_queries.get_match_slots({match(no).id})[match(no).id]
        return [
            s.participant_id for s in sorted(slots, key=lambda s: s.slot_no)
        ]

    p = party.id, tournament.id
    assert _admin_report(*p, match(1), admin_user, 1, 'a').is_ok()
    assert _admin_report(*p, match(2), admin_user, 1, 'b').is_ok()

    # Before the final is played, the winner may still change.
    match1_players = slot_participants(1)
    assert _admin_report(*p, match(1), admin_user, 2, 'c').is_ok()
    assert slot_participants(3)[0] == match1_players[1]

    assert _admin_report(*p, match(3), admin_user, 1, 'd').is_ok()
    final_before = slot_participants(3)

    blocked = _admin_report(*p, match(1), admin_user, 1, 'e')
    assert blocked.is_err()
    assert 'Sieger lässt sich nicht mehr ändern' in blocked.unwrap_err()
    assert slot_participants(3) == final_before
    assert match(3).state.value == 'completed'

    # Correcting only the score keeps working.
    assert _admin_report(*p, match(1), admin_user, 2, 'f').is_ok()
