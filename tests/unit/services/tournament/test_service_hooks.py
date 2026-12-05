"""
Hooks of the services: without an extension, everything stays as is.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from byceps.services.tournament import (
    checkin_service,
    checkin_windows,
    extensions,
    field_changes,
    self_registration,
)
from byceps.services.tournament.checkin_service import CheckinPhase
from byceps.services.tournament.checkin_windows import CheckinWindow
from byceps.services.tournament.models import CheckinState, TournamentStatus


OPEN_AT = datetime(2026, 12, 5, 17, 0)
CLOSE_AT = datetime(2026, 12, 5, 18, 0)


def _tournament(*, status=TournamentStatus.draft, checkin=True):
    return SimpleNamespace(
        id=uuid4(),
        status=status,
        checkin_open_at=OPEN_AT if checkin else None,
        checkin_close_at=CLOSE_AT if checkin else None,
    )


def _participant(checkin_state):
    return SimpleNamespace(id=uuid4(), checkin_state=checkin_state)


@pytest.fixture
def no_policies(monkeypatch):
    monkeypatch.setattr(field_changes, '_policies', [])


@pytest.fixture
def no_resolvers(monkeypatch):
    monkeypatch.setattr(checkin_windows, '_resolvers', [])


# field changes


@pytest.mark.parametrize(
    ('status', 'expected'),
    [
        (TournamentStatus.draft, True),
        (TournamentStatus.live, False),
        (TournamentStatus.closed, False),
        (TournamentStatus.canceled, False),
    ],
)
def test_field_changes_only_in_draft_by_default(no_policies, status, expected):
    tournament = _tournament(status=status)

    assert field_changes.may_change_field(tournament) == expected


def test_field_change_policy_decides_or_passes(no_policies):
    live = _tournament(status=TournamentStatus.live)
    draft = _tournament(status=TournamentStatus.draft)
    field_changes.register_field_change_policy(
        lambda tournament, participant_id: True if tournament is live else None
    )

    assert field_changes.may_change_field(live)
    assert field_changes.may_change_field(draft)


def test_field_change_policy_is_asked_about_the_participant(no_policies):
    live = _tournament(status=TournamentStatus.live)
    changeable_id = uuid4()
    asked = []

    def policy(tournament, participant_id):
        asked.append(participant_id)
        return participant_id == changeable_id

    field_changes.register_field_change_policy(policy)

    assert field_changes.may_change_field(live, changeable_id)
    assert not field_changes.may_change_field(live, uuid4())
    assert not field_changes.may_change_field(live)
    assert asked[0] == changeable_id
    assert asked[2] is None


# check-in windows


def test_window_of_the_tournament_applies_by_default(no_resolvers):
    tournament = _tournament()

    window = checkin_windows.get_checkin_window(
        tournament, stage_id=uuid4(), participant_id=uuid4()
    )

    assert window == CheckinWindow(open_at=OPEN_AT, close_at=CLOSE_AT)
    assert window.is_active


def test_without_window_there_is_no_checkin(no_resolvers):
    tournament = _tournament(checkin=False)

    assert not checkin_service.has_checkin(tournament)
    assert checkin_service.get_checkin_phase(tournament) is None
    assert checkin_service.check_generation_allowed(tournament) is None


@pytest.mark.parametrize(
    ('now', 'expected'),
    [
        (datetime(2026, 12, 5, 16, 59), CheckinPhase.before),
        (OPEN_AT, CheckinPhase.open),
        (CLOSE_AT, CheckinPhase.open),
        (datetime(2026, 12, 5, 18, 1), CheckinPhase.closed),
    ],
)
def test_phase_of_the_tournament_window(no_resolvers, now, expected):
    assert checkin_service.get_checkin_phase(_tournament(), now) == expected


@pytest.mark.parametrize(
    ('checkin', 'expected_states'),
    [
        (False, {'pending', 'checked_in', 'missed'}),
        (True, {'checked_in'}),
    ],
)
def test_selected_participants_by_default(
    no_resolvers, checkin, expected_states
):
    participants = [_participant(state) for state in CheckinState]

    selected = checkin_service.select_checked_in_participants(
        _tournament(checkin=checkin), participants, stage_id=uuid4()
    )

    assert {p.checkin_state.value for p in selected} == expected_states


def test_resolver_applies_another_window_to_some(no_resolvers):
    tournament = _tournament()
    exempt = _participant(CheckinState.pending)
    other = _participant(CheckinState.pending)
    no_window = CheckinWindow(open_at=None, close_at=None)
    checkin_windows.register_checkin_window_resolver(
        lambda _t, _s, participant_id: (
            no_window if participant_id == exempt.id else None
        )
    )

    selected = checkin_service.select_checked_in_participants(
        tournament, [exempt, other]
    )

    assert selected == [exempt]


# self-registration


@pytest.fixture
def no_self_registration_policies(monkeypatch):
    monkeypatch.setattr(self_registration, '_policies', [])
    monkeypatch.setattr(extensions, '_loaded', [True])


def test_users_register_themselves_by_default(no_self_registration_policies):
    assert (
        self_registration.get_self_registration_refusal(_tournament()) is None
    )


def test_self_registration_policy_refuses_or_passes(
    no_self_registration_policies,
):
    refused = _tournament()
    other = _tournament()
    self_registration.register_self_registration_policy(
        lambda tournament: 'Not here.' if tournament is refused else None
    )

    assert self_registration.get_self_registration_refusal(refused) == (
        'Not here.'
    )
    assert self_registration.get_self_registration_refusal(other) is None
