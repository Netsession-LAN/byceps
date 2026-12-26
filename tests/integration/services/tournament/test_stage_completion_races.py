"""
The last matches of a stage, completed at the same time: the stage is
announced as completed exactly once.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import result_service
from byceps.services.tournament.models import MatchState, StageType
from byceps.services.tournament.signals import stage_completed

from .race_helpers import count_ok, errors, run_at_once_after
from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _publish,
    _register_with_tickets,
    _report_as_admin,
)


SCORE = {'display': '1:0', 'slots': {'1': 1, '2': 0}}


@pytest.fixture
def league(admin_app, party, admin_user, make_user, make_ticket_category):
    """A live league of four players: six matches, all ready."""
    tournament = _create_solo_duel(
        party.id, admin_user, 'stage-done-race-', 'NS Stage Done Race'
    )
    stage = _create_stage(
        party.id, tournament.id, admin_user, StageType.league, 'League'
    )
    players = _make_users(make_user, 'NS_StageDone_', 4)
    _register_with_tickets(
        party.id, tournament.id, players, make_ticket_category
    )
    _publish(party.id, tournament.id, admin_user)
    matches = _generate_matches(party.id, tournament.id, stage.id, admin_user)
    assert len(matches) == 6
    assert all(match.state == MatchState.ready for match in matches)
    return tournament, stage, matches


def _enter_result(party, admin_user, tournament, match):
    return _report_as_admin(
        party.id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key=f'admin-{match.id}',
        winner_slot=1,
        score=SCORE,
        admin_comment='Decided.',
    )


def test_the_last_two_matches_at_once_complete_the_stage_once(
    admin_app, party, admin_user, league
):
    tournament, stage, matches = league
    *first, last, second_to_last = matches
    for match in first:
        assert _enter_result(party, admin_user, tournament, match).is_ok()

    announced = []

    def record(sender, **kwargs):
        announced.append(kwargs['stage_id'])

    with stage_completed.connected_to(record):
        # Each call is held right after it has asked whether the stage
        # is completed, so both have asked before either commits.
        outcomes = run_at_once_after(
            admin_app,
            [
                lambda match=match: _enter_result(
                    party, admin_user, tournament, match
                )
                for match in (last, second_to_last)
            ],
            result_service,
            'is_stage_fully_completed',
        )

    assert not errors(outcomes)
    assert count_ok(outcomes) == 2
    assert announced == [stage.id]
