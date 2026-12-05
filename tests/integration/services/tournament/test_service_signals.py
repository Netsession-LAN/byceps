"""
Signals for generated and completed stages and for removed participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from contextlib import contextmanager

from byceps.services.tournament import (
    participant_admin_service,
    registration_service,
)
from byceps.services.tournament.models import StageType
from byceps.services.tournament.participant_state import (
    find_db_active_participant_for_user,
)
from byceps.services.tournament.signals import (
    participant_removed,
    stage_completed,
    stage_generated,
)

from .service_test_helpers import (
    _complete_ready_matches,
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
)


@contextmanager
def _received(signal):
    calls = []

    def receiver(sender, **kwargs):
        calls.append(kwargs)

    with signal.connected_to(receiver):
        yield calls


def _setup(party, admin_user, make_user, make_ticket_category, count=4):
    tournament = _create_solo_duel(
        party.id, admin_user, 'tournament-signals-', 'NS Signals'
    )
    stage = _create_stage(
        party.id,
        tournament.id,
        admin_user,
        StageType.single_elimination,
        'Main Bracket',
    )
    players = _make_users(make_user, 'NS_Signal_', count)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    return tournament, stage, players


def test_generated_and_completed_stage_are_announced(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, stage, _ = _setup(
        party, admin_user, make_user, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)

    with _received(stage_generated) as generated:
        matches = _generate_matches(
            party.id, tournament.id, stage.id, admin_user
        )
    with _received(stage_completed) as completed:
        _complete_ready_matches(
            party.id, tournament.id, admin_user, excluded_match_ids=set()
        )

    assert generated == [
        {
            'party_id': party.id,
            'tournament_id': tournament.id,
            'stage_id': stage.id,
            'match_ids': [match.id for match in matches],
        }
    ]
    assert [
        (call['tournament_id'], call['stage_id']) for call in completed
    ] == [(tournament.id, stage.id)]


def test_withdrawal_and_removal_are_announced(
    admin_app, party, admin_user, make_user, make_ticket_category
):
    tournament, _, players = _setup(
        party, admin_user, make_user, make_ticket_category
    )
    removed_player, withdrawing_player = players[:2]
    removed_participant_id = _participant_id_of(tournament.id, removed_player)

    with _received(participant_removed) as removed:
        assert registration_service.deregister_user(
            party.id, tournament.id, withdrawing_player
        ).is_ok()
        assert participant_admin_service.remove_participant_by_admin(
            party.id,
            tournament.id,
            removed_participant_id,
            admin_user,
            comment='Left the party',
        ).is_ok()

    assert [
        (call['reason_code'], call['initiator_id']) for call in removed
    ] == [
        ('self_deregister', withdrawing_player.id),
        ('admin_removed', admin_user.id),
    ]
    assert removed[1]['participant_id'] == removed_participant_id


def _participant_id_of(tournament_id, user):
    participant = find_db_active_participant_for_user(tournament_id, user.id)
    return participant.id
