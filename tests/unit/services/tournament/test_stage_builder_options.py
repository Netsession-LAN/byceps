"""
Extensions can add options to a preliminary round type of the stage
builder; without one, the planned stages are as before.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from types import SimpleNamespace as NS

import pytest
from wtforms import BooleanField

from byceps.services.tournament import extensions, stage_builder_options
from byceps.services.tournament.blueprints.admin.stage_builder_wizard_forms import (
    get_posted_preliminary_option_values,
)
from byceps.services.tournament.forms.stage import (
    StageBuilderPreliminaryForm,
    stage_builder_preliminary_form_class,
)
from byceps.services.tournament.models import (
    StageBuilderStructure,
    StageType,
)
from byceps.services.tournament.stage_builder_options import (
    build_preliminary_option_settings,
    describe_preliminary_options,
    get_option_values,
    get_preliminary_options,
    PreliminaryOption,
    register_preliminary_option,
)
from byceps.services.tournament.stage_builder_parts import (
    duel_preliminary_settings,
)
from byceps.services.tournament.stage_builder_timing import StageTiming


OPTION = PreliminaryOption(
    preliminary_type=StageType.swiss,
    name='test_swiss_option',
    make_field=lambda: BooleanField('Test'),
    description='Test option',
    default=False,
    to_settings=lambda value, size: {'test_value': value, 'test_size': size},
    describe=lambda value, preview: f'value {value}' if value else None,
)

NO_TIMING = StageTiming(
    match_duration_minutes=None,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)


@pytest.fixture(autouse=True)
def _no_options(monkeypatch):
    extensions.load_extensions()  # so that they add to the real list
    monkeypatch.setattr(stage_builder_options, '_options', [])


def test_without_options_nothing_changes():
    assert get_preliminary_options() == []
    assert build_preliminary_option_settings(StageType.swiss, {}, 8) == {}
    assert describe_preliminary_options(StageType.swiss, {}, {}) == []
    assert stage_builder_preliminary_form_class() is StageBuilderPreliminaryForm


def test_option_is_registered_once():
    register_preliminary_option(OPTION)

    with pytest.raises(ValueError):
        register_preliminary_option(OPTION)

    assert get_preliminary_options() == [OPTION]
    assert get_preliminary_options(StageType.swiss) == [OPTION]
    assert get_preliminary_options(StageType.round_robin_groups) == []


def test_option_values_fall_back_to_default():
    register_preliminary_option(OPTION)

    assert get_option_values(StageType.swiss, {}) == [(OPTION, False)]
    assert get_option_values(StageType.swiss, {OPTION.name: True}) == [
        (OPTION, True)
    ]
    assert get_option_values(None, {OPTION.name: True}) == []


def test_option_becomes_settings_and_review_line():
    register_preliminary_option(OPTION)
    values = {OPTION.name: True}

    assert build_preliminary_option_settings(StageType.swiss, values, 16) == {
        'test_value': True,
        'test_size': 16,
    }
    assert (
        build_preliminary_option_settings(
            StageType.round_robin_groups, values, 16
        )
        == {}
    )
    assert describe_preliminary_options(StageType.swiss, values, {}) == [
        'value True'
    ]
    assert describe_preliminary_options(StageType.swiss, {}, {}) == []


def test_option_without_description_adds_no_line():
    register_preliminary_option(
        PreliminaryOption(
            preliminary_type=StageType.swiss,
            name='silent',
            make_field=lambda: BooleanField('Silent'),
            description='',
            default=True,
            to_settings=lambda value, size: {},
        )
    )

    assert describe_preliminary_options(StageType.swiss, {}, {}) == []


def test_form_gets_a_field_per_option():
    register_preliminary_option(OPTION)

    form_class = stage_builder_preliminary_form_class()

    assert form_class is not StageBuilderPreliminaryForm
    assert issubclass(form_class, StageBuilderPreliminaryForm)
    assert hasattr(form_class, OPTION.name)


@pytest.mark.parametrize(
    ('preliminary_options', 'expected'),
    [
        ({}, {'test_value': False, 'test_size': 8}),
        ({OPTION.name: True}, {'test_value': True, 'test_size': 8}),
    ],
)
def test_preliminary_stage_gets_option_settings(preliminary_options, expected):
    register_preliminary_option(OPTION)
    structure = StageBuilderStructure(
        main_stage_type=StageType.single_elimination,
        main_stage_size=8,
        preliminary_type=StageType.swiss,
        swiss_threshold=3,
        preliminary_options=preliminary_options,
    )

    settings = duel_preliminary_settings(structure, NO_TIMING)

    assert {key: settings[key] for key in expected} == expected


def test_preliminary_stage_without_options_is_unchanged():
    structure = StageBuilderStructure(
        main_stage_type=StageType.single_elimination,
        main_stage_size=8,
        preliminary_type=StageType.swiss,
        swiss_threshold=3,
    )

    settings = duel_preliminary_settings(structure, NO_TIMING)

    assert 'test_value' not in settings
    assert structure.preliminary_options == {}


class _PostedForm(dict):
    def __init__(self, preliminary_type: str, **fields) -> None:
        super().__init__(fields)
        self.preliminary_type = NS(data=preliminary_type)


@pytest.mark.parametrize(
    ('preliminary_type', 'use_preliminary', 'expected'),
    [
        ('swiss', True, {'test_swiss_option': True}),
        ('round_robin_groups', True, {}),
        ('swiss', False, {}),
    ],
)
def test_posted_option_values_of_the_chosen_type_only(
    preliminary_type, use_preliminary, expected
):
    register_preliminary_option(OPTION)
    form = _PostedForm(preliminary_type, test_swiss_option=NS(data=True))

    assert (
        get_posted_preliminary_option_values(form, use_preliminary) == expected
    )
