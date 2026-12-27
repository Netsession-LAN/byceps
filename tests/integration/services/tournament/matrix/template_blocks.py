"""
Block counter for the Jinja templates of the tournament system
(completeness proof N4; `coverage` does not measure templates).

`instrument()` puts a counter call into the template source

-   at the very start (the template got executed, also when it is only
    imported or included),
-   right after every `if`, `elif`, `else` and `for` tag (the block got
    entered),
-   as an added `else` before the `endif` of every `if` without one (the
    `if` got skipped).

The calls print nothing and keep the whitespace control of the tags,
so the output stays the same. `blocks()` lists the same block IDs from
the source; the proof compares both.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
import re


HIT_FUNCTION = '_tournament_block_hit'
ENTERED = 'template'

_TOKEN = re.compile(
    r'\{#.*?#\}'
    r'|\{%(?P<left>[-+]?)\s*(?P<body>.*?)\s*(?P<right>-?)%\}',
    re.DOTALL,
)
_KEYWORD = re.compile(r'\w+')


@dataclass
class _Frame:
    kind: str  # `if` or `for`
    has_else: bool = False


@dataclass
class _Insertion:
    position: int
    text: str


@dataclass
class _Scan:
    path: str
    source: str
    blocks: list[str] = field(default_factory=list)
    insertions: list[_Insertion] = field(default_factory=list)


def blocks(source: str, path: str) -> list[str]:
    """The IDs of all blocks of a template, entry marker first."""
    return _scan(source, path).blocks


def instrument(source: str, path: str) -> str:
    scan = _scan(source, path)
    parts, last = [], 0
    for insertion in sorted(scan.insertions, key=lambda i: i.position):
        parts += [source[last : insertion.position], insertion.text]
        last = insertion.position
    parts.append(source[last:])
    return ''.join(parts)


def _scan(source: str, path: str) -> _Scan:
    scan = _Scan(path, source)
    _add(scan, 0, f'{path}:0:0:{ENTERED}', '')
    stack: list[_Frame] = []
    for match in _tags(source):
        keyword = _keyword(match.group('body'))
        handler = _HANDLERS.get(keyword)
        if handler is not None:
            handler(scan, stack, match)
    return scan


def _tags(source: str) -> Iterator[re.Match]:
    raw = False
    for match in _TOKEN.finditer(source):
        body = match.group('body')
        if body is None:
            continue  # a comment
        keyword = _keyword(body)
        if keyword == 'raw':
            raw = True
        elif keyword == 'endraw':
            raw = False
        elif not raw:
            yield match


def _keyword(body: str | None) -> str:
    found = _KEYWORD.match(body or '')
    return found.group(0) if found else ''


def _block_id(scan: _Scan, match: re.Match, kind: str) -> str:
    start = match.start()
    line = scan.source.count('\n', 0, start) + 1
    column = start - (scan.source.rfind('\n', 0, start) + 1)
    return f'{scan.path}:{line}:{column}:{kind}'


def _add(scan: _Scan, position: int, block_id: str, right: str) -> None:
    scan.blocks.append(block_id)
    call = f"{{{{ {HIT_FUNCTION}('{block_id}') {right}}}}}"
    scan.insertions.append(_Insertion(position, call))


def _enter(scan: _Scan, match: re.Match, kind: str) -> None:
    _add(scan, match.end(), _block_id(scan, match, kind), match['right'])


def _on_if(scan: _Scan, stack: list[_Frame], match: re.Match) -> None:
    stack.append(_Frame('if'))
    _enter(scan, match, 'if')


def _on_elif(scan: _Scan, stack: list[_Frame], match: re.Match) -> None:
    _enter(scan, match, 'elif')


def _on_else(scan: _Scan, stack: list[_Frame], match: re.Match) -> None:
    if not stack:
        return
    frame = stack[-1]
    frame.has_else = True
    _enter(scan, match, 'else' if frame.kind == 'if' else 'for-else')


def _on_for(scan: _Scan, stack: list[_Frame], match: re.Match) -> None:
    stack.append(_Frame('for'))
    _enter(scan, match, 'for')


def _on_endif(scan: _Scan, stack: list[_Frame], match: re.Match) -> None:
    frame = stack.pop() if stack else _Frame('if', has_else=True)
    if frame.has_else:
        return
    block_id = _block_id(scan, match, 'skip')
    scan.blocks.append(block_id)
    text = f"{{%{match['left']} else %}}{{{{ {HIT_FUNCTION}('{block_id}') }}}}"
    scan.insertions.append(_Insertion(match.start(), text))


def _on_endfor(scan: _Scan, stack: list[_Frame], match: re.Match) -> None:
    if stack:
        stack.pop()


_HANDLERS: dict[str, Callable[[_Scan, list[_Frame], re.Match], None]] = {
    'if': _on_if,
    'elif': _on_elif,
    'else': _on_else,
    'for': _on_for,
    'endif': _on_endif,
    'endfor': _on_endfor,
}


def tournament_template_path(filename: str | None) -> str | None:
    """`byceps/services/tournament/…/x.html` for a template file of the
    tournament system, else `None`."""
    if not filename:
        return None
    normalized = filename.replace('\\', '/')
    marker = 'byceps/services/tournament/'
    if marker not in normalized:
        return None
    return marker + normalized.rsplit(marker, 1)[1]
