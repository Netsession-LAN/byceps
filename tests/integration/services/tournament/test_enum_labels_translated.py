"""
Every label function of the tournament enums returns text from the
catalog: on a German page no stage type, status or step stays English.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace

from flask_babel import force_locale
import pytest

from byceps.services.tournament import models
from byceps.services.tournament.blueprints.admin.lifecycle_steps import (
    get_lifecycle_label,
    LifecycleStep,
)
from byceps.services.tournament.enum_labels import (
    enum_label,
    stage_display_name,
    stage_type_display_name,
)
from byceps.services.tournament.models import StageType


# names that are the same in German
SAME_IN_GERMAN = {'Swiss', 'FlatOut 2', 'Team', 'Teams', 'Captain', 'Check-in'}

LABELLED_ENUMS = [
    models.TournamentStatus,
    models.StageStatus,
    models.TournamentMode,
    models.RegistrationMode,
    models.ParticipantType,
    models.ParticipantStatus,
    models.CheckinState,
    models.TeamMemberRole,
    models.MatchState,
]


def _english_and_german(label_function, value) -> tuple[str, str]:
    with force_locale('en'):
        english = label_function(value)
    with force_locale('de'):
        german = label_function(value)
    return english, german


def _assert_translated(english: str, german: str) -> None:
    assert german
    assert german != english or english in SAME_IN_GERMAN


@pytest.mark.parametrize('stage_type', list(StageType))
def test_stage_type_names_are_translated(admin_app, stage_type):
    with admin_app.test_request_context():
        _assert_translated(
            *_english_and_german(stage_type_display_name, stage_type)
        )


def test_double_grand_final_name_is_translated(admin_app):
    stage = SimpleNamespace(
        type=StageType.double_elimination, settings={'grand_final': 'double'}
    )
    with admin_app.test_request_context():
        english, german = _english_and_german(stage_display_name, stage)
    assert english == 'Double Elimination + Double Grand Final'
    assert german == 'Doppel-K.-o. + doppeltes Finale'


@pytest.mark.parametrize(
    'value', [member for enum in LABELLED_ENUMS for member in enum]
)
def test_enum_labels_are_translated(admin_app, value):
    with admin_app.test_request_context():
        english, german = _english_and_german(enum_label, value)
    assert english != value.value
    _assert_translated(english, german)


@pytest.mark.parametrize('step', list(LifecycleStep))
def test_lifecycle_labels_are_translated(admin_app, step):
    with admin_app.test_request_context():
        _assert_translated(*_english_and_german(get_lifecycle_label, step))
