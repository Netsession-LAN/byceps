"""
The checklist "Setup" on the overview before the start.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from datetime import datetime
from types import SimpleNamespace

import pytest

from byceps.services.tournament.blueprints.admin.lifecycle_steps import (
    LifecycleStep,
)
from byceps.services.tournament.blueprints.admin.setup_checklist import (
    build_setup_checklist,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    TournamentMode,
    TournamentStatus,
)


def _tournament(**kwargs):
    values = {
        'status': TournamentStatus.draft,
        'mode': TournamentMode.duel,
        'registration_mode': RegistrationMode.solo,
        'participant_limit': 16,
        'rules_page_slug': None,
        'starts_at': datetime(2026, 12, 5, 18, 0),
        'registration_deadline': None,
        'checkin_open_at': None,
        'checkin_close_at': None,
    }
    values.update(kwargs)
    return SimpleNamespace(**values)


def _context(tournament=None, **kwargs):
    context = {
        'lifecycle_step': LifecycleStep.draft,
        'tournament': tournament or _tournament(),
        'stages': [],
        'prizes': [],
        'selected_rules_template': None,
        'active_participant_count': 3,
    }
    context.update(kwargs)
    return context


def _rows(context):
    return {row.label: row for row in build_setup_checklist(context).rows}


@pytest.mark.parametrize(
    'step',
    [LifecycleStep.draft, LifecycleStep.registration, LifecycleStep.check_in],
)
def test_shown_before_the_start(step):
    assert build_setup_checklist(_context(lifecycle_step=step)) is not None


@pytest.mark.parametrize(
    'step',
    [LifecycleStep.running, LifecycleStep.completed, LifecycleStep.canceled],
)
def test_not_shown_from_the_start_on(step):
    assert build_setup_checklist(_context(lifecycle_step=step)) is None


def test_not_shown_in_a_check_in_after_the_start():
    context = _context(
        _tournament(status=TournamentStatus.live),
        lifecycle_step=LifecycleStep.check_in,
    )

    assert build_setup_checklist(context) is None


def test_rows_of_a_new_tournament_are_open():
    rows = _rows(_context())

    assert list(rows) == [
        'Basic data',
        'Structure',
        'Rules',
        'Check-in',
        'Prizes',
    ]
    assert rows['Basic data'].done
    assert rows['Basic data'].summary == 'Duel, Solo, 16 places'
    assert (rows['Basic data'].tab, rows['Basic data'].anchor) == (
        'settings',
        'general',
    )
    for label, summary, tab in [
        ('Structure', 'no stage', 'stages'),
        ('Rules', 'no rule template selected', 'settings'),
        ('Check-in', 'off', 'settings'),
        ('Prizes', 'none', 'prizes'),
    ]:
        assert not rows[label].done, label
        assert rows[label].summary == summary
        assert rows[label].tab == tab


def test_rows_of_a_set_up_tournament_are_done():
    tournament = _tournament(
        participant_limit=None,
        registration_mode=RegistrationMode.team,
        rules_page_slug='cs2',
        checkin_open_at=datetime(2026, 12, 5, 16, 0),
        checkin_close_at=datetime(2026, 12, 5, 17, 0),
    )
    context = _context(
        tournament,
        stages=[SimpleNamespace(name='Groups'), SimpleNamespace(name='KO')],
        prizes=[object()],
        selected_rules_template=SimpleNamespace(title='CS2 rules'),
    )

    rows = _rows(context)

    assert rows['Basic data'].summary == 'Duel, Teams, no limit'
    assert rows['Structure'].summary == '2 stages: Groups, KO'
    assert rows['Rules'].summary == 'CS2 rules'
    assert ' – ' in rows['Check-in'].summary
    assert rows['Check-in'].anchor == 'checkin'
    assert rows['Prizes'].summary == '1 prize'
    assert all(row.done for row in rows.values())


def test_rule_page_without_template_shows_the_slug():
    rows = _rows(_context(_tournament(rules_page_slug='old-rules')))

    assert rows['Rules'].done
    assert rows['Rules'].summary == 'old-rules'


def test_times_and_participants():
    checklist = build_setup_checklist(_context())

    assert checklist.times.startswith('Start ')
    assert 'registration deadline -' in checklist.times
    assert checklist.times.endswith('check-in off')
    assert checklist.participants == '3 of 16 places taken'


def test_participants_without_limit():
    tournament = _tournament(participant_limit=None)
    context = _context(tournament, active_participant_count=1)

    assert (
        build_setup_checklist(context).participants
        == '1 participant (no limit)'
    )
