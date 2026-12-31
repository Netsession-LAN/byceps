"""
Sources of the completeness proofs besides the evidence files:
coverage data, the documentation, and the German message catalog.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from functools import cache

from babel.messages.extract import extract_from_dir
from babel.messages.pofile import read_po

from .inventory_static import PACKAGE, ROOT


DOCS = ROOT / 'docs' / 'features' / 'tournament'
CATALOG = (
    ROOT / 'byceps' / 'translations' / 'de' / 'LC_MESSAGES' / 'messages.po'
)
METHOD_MAP = [
    ('**.py', 'python'),
    ('**/templates/**.html', 'jinja2'),
]
KEYWORDS = {
    '_': None,
    'gettext': None,
    'lazy_gettext': None,
    'ngettext': (1, 2),
    'lazy_ngettext': (1, 2),
}


def _relative(path: str) -> str:
    normalized = path.replace('\\', '/')
    return 'byceps/' + normalized.split('byceps/', 1)[1]


def coverage_files(coverage: dict) -> Iterator[tuple[str, dict]]:
    for path, data in sorted(coverage['files'].items()):
        relative = _relative(path)
        if relative.startswith('byceps/services/tournament/') or (
            relative.startswith('byceps/cli/commands/')
            and 'tournament' in relative
        ):
            yield relative, data


def executed_functions(coverage: dict) -> set[str]:
    """`path:qualified name` of every function with an executed line."""
    executed = set()
    for path, data in coverage_files(coverage):
        for name, function in data.get('functions', {}).items():
            if name and function['summary']['covered_lines'] > 0:
                executed.add(f'{path}:{name}')
    return executed


@cache
def abstract_methods() -> dict[str, range]:
    """`path:Class.method` of every abstract method of the package, with
    the lines of its body: it is never run, only overridden (an
    exception of N2/N3, see `completeness.py`)."""
    found = {}
    for path in sorted(PACKAGE.rglob('*.py')):
        relative = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                found |= _abstract_in_class(relative, node)
    return found


def _abstract_in_class(relative: str, node: ast.ClassDef) -> dict:
    found = {}
    for item in node.body:
        if isinstance(item, ast.FunctionDef) and _is_abstract(item):
            body = range(item.body[0].lineno, item.end_lineno + 1)
            found[f'{relative}:{node.name}.{item.name}'] = body
    return found


def _is_abstract(function: ast.FunctionDef) -> bool:
    return any(
        getattr(decorator, 'id', getattr(decorator, 'attr', None))
        == 'abstractmethod'
        for decorator in function.decorator_list
    )


def module_of(form_name: str) -> str:
    """`path:Class` of the inventory → `module:Class` of the evidence."""
    path, class_name = form_name.split(':')
    module = path.removesuffix('.py').replace('/', '.')
    return f'{module}:{class_name}'


def template_name(path: str) -> str:
    return path.rsplit('/templates/', 1)[1]


@cache
def doc_text() -> str:
    return '\n'.join(
        path.read_text(encoding='utf-8') for path in sorted(DOCS.glob('*.rst'))
    )


def translation_gaps() -> tuple[int, list[str]]:
    """Every translatable text of the package must have a German,
    non-fuzzy translation in the catalog."""
    with CATALOG.open('rb') as f:
        catalog = read_po(f)
    msgids = _package_msgids()
    gaps = []
    for msgid, where in sorted(msgids.items()):
        message = catalog.get(msgid)
        if message is None:
            gaps.append(f'missing: {msgid!r} ({where})')
        elif message.fuzzy or not message.string:
            gaps.append(f'unsure: {msgid!r} ({where})')
    return len(msgids), gaps


def _package_msgids() -> dict[str, str]:
    msgids = {}
    for filename, lineno, message, _, _ in extract_from_dir(
        str(PACKAGE), METHOD_MAP, keywords=KEYWORDS
    ):
        msgid = message[0] if isinstance(message, tuple) else message
        msgids.setdefault(msgid, f'{filename}:{lineno}')
    return msgids
