"""
A participant who qualifies more than once – from two source stages,
or from two rounds of a free-for-all stage – is not
merged silently: only the last round counts, and the drawing is refused
with the names.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    generation_participants,
    match_queries,
    result_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)

from .service_test_helpers import (
    _complete_ready_matches,
    _create_solo_duel,
    _create_stage,
    _create_tournament,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)

from tests.helpers import generate_token


def _qualifiers_of(party, tournament, stage):
    return generation_participants.get_stage_generation_participants(
        party.id, tournament.id, stage.id
    )


def test_qualified_from_two_source_stages(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    """With three players, the best two of two stages overlap."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-twice-', 'NS Twice'
    )
    sources = [
        _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.single_elimination,
            name,
        )
        for name in ('Source A', 'Source B')
    ]
    final = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Final',
        {
            'participant_source_mode': 'stage_qualifiers',
            'qualifier_source_stage_ids': [str(s.id) for s in sources],
            'qualifier_top_n': 2,
        },
    )
    players = _make_users(make_user, 'NS_Twice_', 3)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    for source in sources:
        _generate_matches(party.id, tournament.id, source.id, admin_user)
    _complete_ready_matches(
        party.id, tournament.id, admin_user, excluded_match_ids=set()
    )

    result = _qualifiers_of(party, tournament, final)

    assert result.is_err()
    message = result.unwrap_err()
    assert message.startswith('Diese Teilnehmer haben sich mehrfach')
    named = [p.screen_name for p in players if p.screen_name in message]
    assert len(named) >= 1


def _complete_ready_ffa_matches(party, tournament, admin_user) -> None:
    """Place the filled slots in slot order, round by round."""
    for _ in range(10):
        matches = [
            match
            for match in match_queries.get_matches_for_tournament(
                party.id, tournament.id
            )
            if match.state.value == 'ready'
        ]
        if not matches:
            return
        slots_by_match_id = match_queries.get_match_slots(
            {match.id for match in matches}
        )
        for match in matches:
            filled = sorted(
                slot.slot_no
                for slot in slots_by_match_id[match.id]
                if slot.participant_id is not None
            )
            result_service.report_result(
                party.id,
                tournament.id,
                match.id,
                result_service.ResultSubmission(
                    actor_user_id=admin_user.id,
                    idempotency_key='ffa-' + generate_token(),
                    winner_slot=filled[0],
                    ranking={
                        'placements': {
                            str(slot_no): place
                            for place, slot_no in enumerate(filled, start=1)
                        }
                    },
                    actor_is_admin_or_referee=True,
                    admin_comment='Test',
                ),
            ).unwrap()
    raise AssertionError('The stage did not settle.')


def test_best_per_match_of_a_free_for_all_of_several_rounds(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    """Only the matches of the last round count."""
    tournament = _create_tournament(
        party.id,
        admin_user,
        'tournament-twice-ffa-',
        title='NS Twice FFA',
        mode=TournamentMode.ffa,
        registration_mode=RegistrationMode.solo,
    )
    preliminary = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.ffa_single_elimination,
        'Heats',
        {'max_players_per_match': 4},
    )
    final = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.ffa_simple,
        'Final',
        {
            'max_players_per_match': 8,
            'participant_source_mode': 'stage_match_qualifiers',
            'qualifier_source_stage_ids': [str(preliminary.id)],
            'qualifier_top_n_per_match': 2,
        },
    )
    players = _make_users(make_user, 'NS_TwiceFFA_', 8)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    _generate_matches(party.id, tournament.id, preliminary.id, admin_user)
    _complete_ready_ffa_matches(party, tournament, admin_user)
    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    assert max(match.round_no for match in matches) == 2

    qualifiers = _qualifiers_of(party, tournament, final).unwrap()

    assert len(qualifiers) == 2
    assert len({q.id for q in qualifiers}) == 2
