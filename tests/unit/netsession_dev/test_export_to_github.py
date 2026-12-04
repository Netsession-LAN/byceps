"""Netsession: which files the GitHub export publishes, and where."""

import importlib.util
import tomllib
from pathlib import Path

import pytest


_SCRIPT = (
    Path(__file__).parents[3]
    / 'scripts'
    / 'netsession_dev'
    / 'export_to_github.py'
)


# The script is not part of the public GitHub export, its tests are.
pytestmark = pytest.mark.skipif(
    not _SCRIPT.exists(), reason='export script not in this checkout'
)


@pytest.fixture(scope='module')
def export():
    spec = importlib.util.spec_from_file_location('export_to_github', _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


UPSTREAM_PATHS = {b'byceps/application.py', b'.scrutinizer.yml'}


@pytest.mark.parametrize(
    ('path', 'expected'),
    [
        (b'byceps/application.py', b'byceps/application.py'),
        (b'.scrutinizer.yml', b'.scrutinizer.yml'),
        (
            b'byceps/services/netsession_tourney/x.py',
            b'byceps/services/netsession_tourney/x.py',
        ),
        (
            b'.github/workflows/netsession-tests.yml',
            b'.github/workflows/netsession-tests.yml',
        ),
        # The strict config stays private (ns-quality in GitLab) ...
        (b'.qlty/qlty.toml', None),
        # ... the fork gets the upstream-like one in its place.
        (b'scripts/netsession_dev/github_fork_qlty.toml', b'.qlty/qlty.toml'),
        (b'docs/netsession/handover/STATUS.md', None),
        (b'CLAUDE.md', None),
        (b'TEMP_turnierregeln_cs2_5on5.md', None),
    ],
)
def test_public_name(export, path, expected):
    assert export.public_name(path, UPSTREAM_PATHS) == expected


SMELL_CHECKS = [
    'boolean_logic',
    'nested_control_flow',
    'function_parameters',
    'return_statements',
    'file_complexity',
    'function_complexity',
    'identical_code',
    'similar_code',
]


def test_fork_qlty_config_runs_no_checks_and_no_smells():
    config = tomllib.loads(
        (_SCRIPT.parent / 'github_fork_qlty.toml').read_text()
    )

    assert 'plugin' not in config
    smells = config['smells']
    assert smells['mode'] == 'disabled'
    for check in SMELL_CHECKS:
        assert smells[check] == {'enabled': False}, check


@pytest.mark.parametrize(
    ('path', 'expected'),
    [
        # The fork's qlty config is a rename target, so the leak check
        # must accept it (export job failed on it on 2026-12-03) ...
        (b'.qlty/qlty.toml', True),
        (b'byceps/application.py', True),
        # ... while private files still count as leaks.
        (b'docs/netsession/handover/STATUS.md', False),
        (b'scripts/netsession_dev/github_fork_qlty.toml', False),
        (b'CLAUDE.md', False),
    ],
)
def test_is_published(export, path, expected):
    assert export.is_published(path, UPSTREAM_PATHS) is expected
