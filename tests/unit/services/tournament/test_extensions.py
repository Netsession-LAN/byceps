"""
Extensions are found by their `extension` module, not by a list.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from pathlib import Path

import pytest

from byceps.services import tournament as tournament_package
from byceps.services.tournament import (
    extensions,
    stage_pairs,
    stage_templates,
)
from byceps.services.tournament.engines import registry
from byceps.services.tournament.models import (
    StageFamily,
    StageType,
    TournamentMode,
)


CORE_SUBPACKAGES = ['blueprints', 'dbmodels', 'engines', 'forms']


def test_core_subpackages_are_no_extensions():
    names = extensions.find_extension_module_names()

    for subpackage in CORE_SUBPACKAGES:
        assert f'byceps.services.tournament.{subpackage}.extension' not in names


def test_subpackages_with_extension_module_are_found(tmp_path, monkeypatch):
    _make_package(tmp_path / 'zeta', 'extension.py')
    _make_package(tmp_path / 'alpha', 'extension.py')
    _make_package(tmp_path / 'other', 'helpers.py')
    _make_package(tmp_path / 'nested', 'extension/__init__.py')
    (tmp_path / 'extension.py').write_text('')  # not in a subpackage
    monkeypatch.setattr(
        tournament_package,
        '__path__',
        [str(tmp_path)],
    )

    assert extensions.find_extension_module_names() == [
        'byceps.services.tournament.alpha.extension',
        'byceps.services.tournament.nested.extension',
        'byceps.services.tournament.zeta.extension',
    ]


def test_without_extensions_nothing_is_called(monkeypatch):
    monkeypatch.setattr(extensions, 'find_extension_module_names', lambda: [])

    assert extensions.get_extension_timer_tasks() == []


def test_extensions_are_loaded_once(monkeypatch):
    loaded = []
    monkeypatch.setattr(extensions, '_loaded', [])
    monkeypatch.setattr(
        extensions, '_load_extensions', lambda: loaded.append(True) or []
    )

    extensions.load_extensions()
    extensions.load_extensions()

    assert loaded == [True]


@pytest.mark.parametrize(
    'look_up',
    [
        lambda: stage_pairs.get_main_stage_types(StageFamily.duel),
        lambda: stage_pairs.get_preliminary_stage_types(StageFamily.duel),
        lambda: stage_pairs.is_stage_pair_allowed(
            StageFamily.duel, None, StageType.single_elimination
        ),
        lambda: stage_templates.get_stage_templates(TournamentMode.duel),
        lambda: stage_templates.get_stage_template('league'),
        lambda: registry.find_stage_engine(StageType.swiss),
    ],
)
def test_hooks_are_looked_up_with_the_extensions_loaded(monkeypatch, look_up):
    loaded = []
    monkeypatch.setattr(extensions, '_loaded', [])
    monkeypatch.setattr(
        extensions, '_load_extensions', lambda: loaded.append(True) or []
    )

    look_up()

    assert loaded == [True]


def _make_package(path: Path, module: str) -> None:
    (path / module).parent.mkdir(parents=True, exist_ok=True)
    (path / '__init__.py').write_text('')
    (path / module).write_text('')
