"""
The tournament styles use variables that a site may set for its own
design. Each of them needs a default, or a site that does not set it
loses every declaration that uses it.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from pathlib import Path
import re

import pytest


ROOT = Path(__file__).parents[4]
TOURNAMENT = ROOT / 'byceps' / 'services' / 'tournament' / 'blueprints'
SITE_STYLE = TOURNAMENT / 'site' / 'static' / 'style'
ADMIN_STYLE = TOURNAMENT / 'admin' / 'static' / 'style'
COMMON_CSS = ROOT / 'byceps' / 'static' / 'style' / 'common.css'

DEFAULTS_PATTERN = re.compile(r':where\(:root\)\s*\{(?P<body>[^}]*)\}')
DEFINITION_PATTERN = re.compile(r'(--[\w-]+)\s*:')
USE_WITHOUT_FALLBACK_PATTERN = re.compile(r'var\(\s*(--[\w-]+)\s*\)')
# Fixed colours: hex values and rgb(a)/hsl(a) functions.
COLOR_PATTERN = re.compile(r'#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(')


def _read(path: Path) -> str:
    return path.read_text(encoding='utf-8')


def _defaults_block(path: Path) -> str:
    match = DEFAULTS_PATTERN.search(_read(path))
    assert match is not None, f'{path.name} has no `:where(:root)` block'
    return match.group('body')


def _defined_names(paths: list[Path]) -> set[str]:
    names: set[str] = set()
    for path in paths:
        names.update(DEFINITION_PATTERN.findall(_read(path)))
    return names


@pytest.mark.parametrize(
    'style_dir', [SITE_STYLE, ADMIN_STYLE], ids=['site', 'admin']
)
def test_every_variable_without_fallback_is_defined(style_dir):
    paths = sorted(style_dir.glob('*.css'))
    defined = _defined_names(paths + [COMMON_CSS])

    undefined = {
        f'{path.name}: {name}'
        for path in paths
        for name in USE_WITHOUT_FALLBACK_PATTERN.findall(_read(path))
        if name not in defined
    }

    assert undefined == set()


@pytest.mark.parametrize(
    'path',
    [SITE_STYLE / 'tournament.css', ADMIN_STYLE / 'tournament.css'],
    ids=['site', 'admin'],
)
def test_defaults_have_no_hard_coded_colors(path):
    body = _defaults_block(path)

    assert DEFINITION_PATTERN.findall(body)
    assert COLOR_PATTERN.findall(body) == []


@pytest.mark.parametrize(
    'path',
    [SITE_STYLE / 'tournament.css', ADMIN_STYLE / 'tournament.css'],
    ids=['site', 'admin'],
)
def test_defaults_do_not_use_plain_root(path):
    # A plain `:root` would override the values of a site, as the
    # tournament styles are loaded after the site styles.
    assert not re.search(r'(?m)^:root\s*\{', _read(path))
