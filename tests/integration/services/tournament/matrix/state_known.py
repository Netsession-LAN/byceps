"""
Checking a cell of the state tables against its target, with the known
deviations of the code (by finding) and the error messages the error
keys of the tables stand for.

Strict both ways, as for the invariants and the permission matrix: a
deviation no rule explains fails the cell; a rule whose cell meets its
target fails, too (the finding is fixed and the rule has to go).

A forbidden cell also needs the right reason: its error key (`err:…`)
must name a message (`ErrorTexts`), and the message shown must be one
of them. A key without a message, or another message, is a deviation
like any other (`no message for err:…`, `other message`). Where two
reasons hold, the cell names both (`err:a | err:b`, the reason of the
situation first); a message for either of them is right.

The messages are named as written in the code (the message IDs of the
catalogs); a message shown in any language of the catalogs counts.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from gettext import GNUTranslations
from pathlib import Path
import re

import pytest

import byceps

from .state_requests import FORBIDDEN, Observation, meets, outcome


NO_MESSAGE = 'no message for the error key'
OTHER_MESSAGE = 'other message'
_KEY = re.compile(r'err:([a-z_0-9]+)')
_PLACEHOLDER = re.compile(r'%\(\w+\)[sd]|%[sd]')
_CATALOGS = Path(byceps.__file__).parent / 'translations'


@dataclass(frozen=True, kw_only=True)
class KnownStateDeviation:
    finding: str
    summary: str
    applies: Callable[[dict], bool]  # which cells
    actual: str  # the outcome the code gives instead


# error key → the messages it stands for (message IDs, as in the code)
ErrorTexts = dict[str, tuple[str, ...]]


def error_keys(row: dict) -> list[str]:
    """The error keys of a cell: one, or two where two reasons hold."""
    if ' | err:' in row['expectation']:
        return _KEY.findall(row['expectation'])
    match = _KEY.search(row['expectation'])
    return [match.group(1)] if match else []


def actual_of(row: dict, observation: Observation, texts: ErrorTexts) -> str:
    """The outcome in the words of the table, including the reason of a
    refusal when the cell expects one."""
    actual = (
        'unreachable'
        if (
            row['expected'] == 'unreachable'
            and meets('unreachable', observation)
        )
        else outcome(observation)
    )
    if row['expected'] != FORBIDDEN or actual != FORBIDDEN:
        return actual
    keys = [key for key in error_keys(row) if key in texts]
    if not error_keys(row) or not observation.errors:
        return actual
    if not keys:
        return f'{FORBIDDEN} ({NO_MESSAGE})'
    if not any(
        shows(message, error)
        for key in keys
        for message in texts[key]
        for error in observation.errors
    ):
        return f'{FORBIDDEN} ({OTHER_MESSAGE}: {observation.errors[0]})'
    return actual


def message_pattern(message: str) -> str:
    """A regular expression for the message in English or in the
    language of a catalog."""
    return '(?:' + '|'.join(p.pattern for p in _patterns(message)) + ')'


def shows(message: str, error: str) -> bool:
    """Whether the error shown contains the message, in English or in
    the language of a catalog (values of placeholders may differ)."""
    return any(pattern.search(error) for pattern in _patterns(message))


@cache
def _patterns(message: str) -> tuple[re.Pattern, ...]:
    texts = {message} | {catalog.gettext(message) for catalog in _catalogs()}
    return tuple(_pattern(text) for text in sorted(texts))


def _pattern(text: str) -> re.Pattern:
    parts = _PLACEHOLDER.split(text)
    return re.compile('.+?'.join(re.escape(part) for part in parts))


@cache
def _catalogs() -> tuple[GNUTranslations, ...]:
    catalogs = []
    for path in sorted(_CATALOGS.glob('*/LC_MESSAGES/messages.mo')):
        with path.open('rb') as f:
            catalogs.append(GNUTranslations(f))
    return tuple(catalogs)


def assert_state_cell(
    row: dict,
    observation: Observation,
    rules: list[KnownStateDeviation],
    texts: ErrorTexts,
) -> None:
    actual = actual_of(row, observation, texts)
    found = [rule for rule in rules if rule.applies(row)]
    assert len(found) <= 1, f'{row["cell"]}: rules overlap'
    known = found[0] if found else None
    if actual == row['expected']:
        if known is not None:
            pytest.fail(
                f'{row["cell"]}: known finding no longer occurs, remove the '
                f'rule: {known.summary}'
            )
        return
    description = (
        f'{row["cell"]} {row["action"]} [{row["variant"]}] in '
        f'{row["state"]}: expected {row["expected"]} '
        f'({row["expectation"]}), got {actual}'
    )
    assert known is not None, description
    assert _same(actual, known.actual), (
        f'{description} (rule says {known.actual})'
    )
    pytest.xfail(f'{known.finding}: {known.summary}')


def _same(actual: str, ruled: str) -> bool:
    """A rule names the outcome; for another message it may name only
    the start (the message text follows the colon)."""
    return actual == ruled or (ruled.endswith(':') and actual.startswith(ruled))
