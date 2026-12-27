"""
Best-of series in a knockout stage: the number of games by round and
role, the check of reported results, the tag and the API settings – and
nothing of it without settings.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import pytest

from byceps.services.tournament import (
    match_tags,
    result_service,
    tournament_queries,
)
from byceps.services.tournament.blueprints.api.serializers import (
    _serialize_display_settings,
)
from byceps.services.tournament.models import StageType
from byceps.services.user import user_service

from .service_test_helpers import (
    _create_solo_duel,
    _create_stage,
    _generate_matches,
    _make_users,
    _matches_with_slots,
    _publish,
    _register_with_tickets,
    _report_as_admin,
    _report_as_player,
)

from tests.helpers import generate_token


def _score(slot_1, slot_2):
    return {
        'display': f'{slot_1}:{slot_2}',
        'slots': {'1': slot_1, '2': slot_2},
    }


@pytest.fixture
def make_live_stage(party, admin_user, make_user, make_ticket_category):
    def _wrapper(settings, stage_type=StageType.single_elimination, count=4):
        tournament = _create_solo_duel(
            party.id, admin_user, 'tournament-bo-', 'Bo Cup ' + generate_token()
        )
        stage = _create_stage(
            party.id, tournament.id, admin_user, stage_type, 'Main', settings
        )
        players = _make_users(make_user, 'Bo_', count)
        _register_with_tickets(
            party.id, tournament.id, players, make_ticket_category
        )
        _publish(party.id, tournament.id, admin_user)
        _generate_matches(party.id, tournament.id, stage.id, admin_user)
        matches, slots_by_match_id = _matches_with_slots(
            party.id, tournament.id
        )
        return tournament, matches, slots_by_match_id

    return _wrapper


def _player_of(slots, slot_no):
    return next(slot for slot in slots if slot.slot_no == slot_no)


def _report(tournament, match, admin_user, winner_slot, score, key):
    return _report_as_admin(
        tournament.party_id,
        tournament.id,
        match.id,
        admin_user,
        idempotency_key=key,
        winner_slot=winner_slot,
        score=score,
        admin_comment='Entered',
    )


def _by_round(matches):
    return {
        round_no: sorted(
            (m for m in matches if m.round_no == round_no),
            key=lambda m: m.match_no,
        )
        for round_no in {m.round_no for m in matches}
    }


def test_series_by_round_and_role(admin_app, make_live_stage, admin_user):
    tournament, matches, _ = make_live_stage(
        {'best_of': 3, 'best_of_by_round': {'final': 5}}
    )
    rounds = _by_round(matches)
    semi_final = rounds[1][0]
    final = next(
        m for m in rounds[2] if match_tags.get_match_tags(m) == ['Bo5']
    )
    third_place = next(m for m in rounds[2] if m.id != final.id)

    assert match_tags.get_match_tags(semi_final) == ['Bo3']
    assert match_tags.get_match_tags(third_place) == ['Bo3']
    assert _serialize_display_settings(final) == {'best_of': 5, 'map_count': 5}

    refused = _report(tournament, semi_final, admin_user, 1, _score(1, 0), 'a')
    assert 'Best of 3' in refused.unwrap_err()
    assert _report(
        tournament, semi_final, admin_user, 1, _score(2, 1), 'b'
    ).is_ok()


def test_series_check_for_a_player(admin_app, make_live_stage):
    tournament, matches, slots_by_match_id = make_live_stage({'best_of': 3})
    match = _by_round(matches)[1][0]
    participant_id = _player_of(slots_by_match_id[match.id], 1).participant_id
    player = _user_of_participant(tournament, participant_id)

    def report(score, key):
        return _report_as_player(
            tournament.party_id,
            tournament.id,
            match.id,
            player,
            idempotency_key=key,
            winner_slot=1,
            score=score,
        )

    assert 'Best of 3' in report(_score(3, 0), 'p1').unwrap_err()
    assert 'Best of 3' in report(_score(2, 2), 'p2').unwrap_err()
    assert report(_score(2, 0), 'p3').is_ok()


def test_walkover_ends_a_series(admin_app, make_live_stage, admin_user):
    tournament, matches, _ = make_live_stage({'best_of': 5})
    match = _by_round(matches)[1][0]

    result = result_service.apply_walkover_result(
        tournament.party_id,
        tournament.id,
        match.id,
        admin_user,
        result_service.WalkoverSubmission(
            winner_slot=2, idempotency_key='bo-walkover', comment='No show'
        ),
    )

    assert result.is_ok()


def test_round_number_of_a_league(admin_app, make_live_stage, admin_user):
    _, matches, _ = make_live_stage(
        {'best_of': 1, 'best_of_by_round': {'2': 3, 'final': 7}},
        stage_type=StageType.league,
    )
    rounds = _by_round(matches)

    assert match_tags.get_match_tags(rounds[1][0]) == ['Bo1']
    assert match_tags.get_match_tags(rounds[2][0]) == ['Bo3']


def test_without_settings_nothing_changes(
    admin_app, make_live_stage, admin_user
):
    tournament, matches, _ = make_live_stage({})
    match = _by_round(matches)[1][0]

    assert match_tags.get_match_tags(match) == []
    assert _serialize_display_settings(match) == {}
    assert _report(tournament, match, admin_user, 1, _score(1, 0), 'n').is_ok()


def _user_of_participant(tournament, participant_id):
    participant = next(
        p
        for p in tournament_queries.get_participants_for_tournament(
            tournament.party_id, tournament.id
        )
        if p.id == participant_id
    )
    return user_service.get_user(participant.user_id)
