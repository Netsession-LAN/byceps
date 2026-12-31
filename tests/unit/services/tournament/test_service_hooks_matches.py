"""
Hooks about matches and the registration window: without an extension,
everything stays as is.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from byceps.services.tournament import (
    match_tags,
    registration_window,
    result_checks,
    stage_settings_merge,
)
from byceps.services.tournament.match_tags import MatchRef
from byceps.services.tournament.models import TournamentStatus
from byceps.services.tournament.registration_window import RegistrationAction
from byceps.services.tournament.result_checks import ResultToCheck
from byceps.util.result import Err, Ok


NOW = datetime(2026, 12, 5, 17, 0)


def _match(round_no=1):
    return SimpleNamespace(id=uuid4(), stage_id=uuid4(), round_no=round_no)


def _result(score=None):
    return ResultToCheck(
        tournament=SimpleNamespace(id=uuid4()),
        stage=SimpleNamespace(id=uuid4(), settings={}),
        match=match_tags.to_match_ref(_match()),
        winner_slot=1,
        score=score if score is not None else {'slots': {'1': 2, '2': 0}},
        by_admin=False,
    )


def _tournament(*, status=TournamentStatus.draft, registration_open=True):
    return SimpleNamespace(
        id=uuid4(),
        status=status,
        registration_open=registration_open,
        registration_deadline=None,
    )


@pytest.fixture
def no_extensions(monkeypatch):
    monkeypatch.setattr(result_checks, '_checks', [])
    monkeypatch.setattr(match_tags, '_tag_providers', [])
    monkeypatch.setattr(match_tags, '_display_settings_providers', [])
    monkeypatch.setattr(registration_window, '_policies', [])


# result checks


def test_every_result_passes_by_default(no_extensions):
    assert result_checks.get_result_refusal(_result()) is None


def test_result_check_refuses_or_passes(no_extensions):
    result_checks.register_result_check(
        lambda result: 'too many' if result.score['slots']['1'] > 2 else None
    )

    assert result_checks.get_result_refusal(_result()) is None
    assert (
        result_checks.get_result_refusal(_result({'slots': {'1': 3, '2': 0}}))
        == 'too many'
    )


def test_first_refusing_check_wins(no_extensions):
    asked = []

    def passing(result):
        asked.append('passing')
        return None

    result_checks.register_result_check(passing)
    result_checks.register_result_check(lambda result: 'first')
    result_checks.register_result_check(lambda result: 'second')

    assert result_checks.get_result_refusal(_result()) == 'first'
    assert asked == ['passing']


def test_walkover_is_never_checked(no_extensions):
    result_checks.register_result_check(lambda result: 'refused')

    assert result_checks.get_result_refusal(_result({'walkover': True})) is None


# match tags


def test_match_has_no_tags_by_default(no_extensions):
    assert match_tags.get_match_tags(_match()) == []
    assert match_tags.get_match_tags(None) == []


def test_tags_of_all_providers_in_order(no_extensions):
    asked = []

    def provider(match_ref):
        asked.append(match_ref)
        return ['Bo3'] if match_ref.round_no == 2 else []

    match_tags.register_match_tag_provider(provider)
    match_tags.register_match_tag_provider(lambda match_ref: ['Final'])
    match = _match(round_no=2)

    assert match_tags.get_match_tags(match) == ['Bo3', 'Final']
    assert match_tags.get_match_tags(_match(round_no=1)) == ['Final']
    assert asked[0] == MatchRef(
        id=match.id, stage_id=match.stage_id, round_no=2
    )


def test_match_has_no_display_settings_by_default(no_extensions):
    assert match_tags.get_match_display_settings(_match()) == {}


def test_earlier_display_settings_provider_wins(no_extensions):
    match_tags.register_match_display_settings_provider(
        lambda match_ref: {'best_of': 3}
    )
    match_tags.register_match_display_settings_provider(
        lambda match_ref: {'best_of': 5, 'map_count': 5}
    )

    assert match_tags.get_match_display_settings(_match()) == {
        'best_of': 3,
        'map_count': 5,
    }


# registration window


@pytest.mark.parametrize(
    ('status', 'registration_open', 'expected'),
    [
        (TournamentStatus.draft, True, None),
        (TournamentStatus.draft, False, 'The registration is closed.'),
        (
            TournamentStatus.live,
            True,
            'Registration is only possible before the tournament starts.',
        ),
    ],
)
def test_entry_window_by_default(
    no_extensions, status, registration_open, expected
):
    tournament = _tournament(status=status, registration_open=registration_open)

    refusal = registration_window.get_entry_window_refusal(tournament, NOW)

    assert refusal == expected


def test_entry_window_ends_with_the_deadline_by_default(no_extensions):
    tournament = _tournament()
    tournament.registration_deadline = NOW - timedelta(minutes=1)

    refusal = registration_window.get_entry_window_refusal(tournament, NOW)

    assert refusal == 'The registration deadline has passed.'


@pytest.mark.parametrize(
    ('status', 'allowed'),
    [
        (TournamentStatus.draft, True),
        (TournamentStatus.live, False),
        (TournamentStatus.closed, False),
        (TournamentStatus.canceled, False),
    ],
)
def test_withdrawal_only_in_draft_by_default(no_extensions, status, allowed):
    tournament = _tournament(status=status)

    refusal = registration_window.get_withdrawal_window_refusal(tournament, NOW)

    assert (refusal is None) == allowed


def test_window_policy_decides_or_passes(no_extensions):
    live = _tournament(status=TournamentStatus.live)
    draft = _tournament(registration_open=False)

    def policy(tournament, action, now):
        if tournament is not live:
            return None
        if action == RegistrationAction.enter:
            return Ok(None)
        return Err('No withdrawing now.')

    registration_window.register_registration_window_policy(policy)

    assert registration_window.get_entry_window_refusal(live, NOW) is None
    assert (
        registration_window.get_withdrawal_window_refusal(live, NOW)
        == 'No withdrawing now.'
    )
    assert (
        registration_window.get_entry_window_refusal(draft, NOW)
        == 'The registration is closed.'
    )


def test_first_deciding_window_policy_wins(no_extensions):
    live = _tournament(status=TournamentStatus.live)
    registration_window.register_registration_window_policy(
        lambda tournament, action, now: None
    )
    registration_window.register_registration_window_policy(
        lambda tournament, action, now: Err('first')
    )
    registration_window.register_registration_window_policy(
        lambda tournament, action, now: Ok(None)
    )

    assert registration_window.get_entry_window_refusal(live, NOW) == 'first'


# settings of the stage form


def test_settings_of_extensions_are_kept_unless_registered(monkeypatch):
    monkeypatch.setattr(
        stage_settings_merge, '_extension_form_setting_keys', set()
    )
    existing = {'group_size': 4, 'extension_key': 3, 'other_key': 1}

    merged = stage_settings_merge.merge_stage_settings(
        existing, {'group_size': 8}, type_changed=False
    )

    assert merged == {'group_size': 8, 'extension_key': 3, 'other_key': 1}


def test_registered_settings_are_removed_when_not_sent(monkeypatch):
    monkeypatch.setattr(
        stage_settings_merge, '_extension_form_setting_keys', set()
    )
    stage_settings_merge.register_form_setting_keys({'extension_key'})
    stage_settings_merge.register_form_setting_keys({'second_key'})
    existing = {'extension_key': 3, 'second_key': 5, 'other_key': 1}

    merged = stage_settings_merge.merge_stage_settings(
        existing, {'second_key': 7}, type_changed=False
    )

    assert merged == {'second_key': 7, 'other_key': 1}
