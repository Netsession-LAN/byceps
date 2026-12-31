"""
Swiss with few participants: below the threshold it is refused;
played through, no empty match stays pending; the public board
shows every participant in the pool of their record and in the result.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    match_generation,
    match_queries,
    tournament_queries,
)
from byceps.services.tournament.blueprints.site.match_render_data import (
    MatchRenderData,
)
from byceps.services.tournament.blueprints.site.swiss_public_rendering import (
    build_swiss_bracket_sections,
)
from byceps.services.tournament.double_grand_final import get_match_results
from byceps.services.tournament.models import MatchState, StageType

from .service_test_helpers import (
    _complete_ready_matches,
    _create_solo_duel,
    _create_stage,
    _make_users,
    _publish,
    _register_with_tickets,
)


@pytest.fixture
def make_swiss(admin_app, party, admin_user, make_user, make_ticket_category):
    """Return a factory: a live solo duel with a Swiss stage of the
    threshold and as many ready players as given."""

    def _make(count, threshold):
        tournament = _create_solo_duel(
            party.id, admin_user, 'swiss-small-', 'Swiss Small'
        )
        stage = _create_stage(
            party.id,
            tournament.id,
            admin_user,
            StageType.swiss,
            'Swiss',
            settings={'swiss_threshold': threshold},
        )
        players = _make_users(make_user, 'SwissSmall_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        _publish(party.id, tournament.id, admin_user)
        return tournament, stage

    return _make


@pytest.mark.parametrize(('count', 'threshold'), [(2, 3), (2, 4), (3, 4)])
def test_fewer_participants_than_the_threshold_are_refused(
    party, admin_user, make_swiss, count, threshold
):
    tournament, stage = make_swiss(count, threshold)

    result = match_generation.generate_stage_matches(
        party.id, tournament.id, stage.id, admin_user
    )

    assert result.is_err()
    assert f'mindestens {threshold} Teilnehmer' in result.unwrap_err()


@pytest.mark.parametrize(
    ('count', 'threshold'),
    [(2, 2), (3, 2), (3, 3), (4, 2), (4, 3), (4, 4), (5, 3), (6, 3), (7, 3)],
)
def test_no_empty_match_stays_pending(
    party, admin_user, make_swiss, count, threshold
):
    tournament, stage = make_swiss(count, threshold)
    assert match_generation.generate_stage_matches(
        party.id, tournament.id, stage.id, admin_user
    ).is_ok()

    _complete_ready_matches(
        party.id, tournament.id, admin_user, excluded_match_ids=set()
    )

    matches = match_queries.get_matches_for_tournament(party.id, tournament.id)
    slots = match_queries.get_match_slots({m.id for m in matches})
    hanging = [
        (m.round_no, m.match_no)
        for m in matches
        if m.state != MatchState.completed
        and not any(s.participant_id for s in slots.get(m.id, []))
    ]
    assert hanging == []
    sections = _board(party, tournament, matches, slots)
    _assert_board_complete(sections, count)


def _board(party, tournament, matches, slots):
    participants = tournament_queries.get_participants_for_tournament(
        party.id, tournament.id
    )
    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    data = MatchRenderData(
        slots_by_match_id=slots,
        results_by_match_id=get_match_results({m.id for m in matches}),
        participants_by_id={p.id: p for p in participants},
        users_by_id={},
        slot_scores_by_match_id={},
        match_labels_by_id={},
        skipped_match_ids=set(),
        stages_by_id={stage.id: stage for stage in stages},
    )
    return build_swiss_bracket_sections(matches, data)


def _assert_board_complete(sections, count) -> None:
    [section] = sections
    for display_round in section['rounds']:
        for pool in display_round['pools']:
            shown = {
                slot['participant'].id
                for item in pool['matches']
                for slot in item['slots']
                if slot['participant'] is not None
            }
            assert pool['participant_count'] == len(shown), pool['label']

    result_round = section['rounds'][-1]
    assert result_round['is_sidecar']
    finished = [
        row['participant'].id
        for outcome in result_round['outcomes']
        for row in outcome['participants']
    ]
    assert all(o['pending_count'] == 0 for o in result_round['outcomes'])
    assert len(finished) == len(set(finished))
    assert len(finished) <= count
