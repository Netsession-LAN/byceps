"""
byceps.services.tournament.blueprints.site.match_label_kinds
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The kind of a match (final, semi-final, winner bracket …) behind its
internal label, and the translated label to show.

The internal labels ("WB Semi #1", "Grand Final", "Consolation Final" …)
stay as they are: the API hands them out unchanged. Logic asks for the
kind; templates show the display label.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re

from flask_babel import gettext


class MatchKind(Enum):
    match = 'match'
    final = 'final'
    semi_final = 'semi_final'
    third_place = 'third_place'
    qualification = 'qualification'
    winner_round = 'winner_round'
    winner_semi_final = 'winner_semi_final'
    winner_final = 'winner_final'
    loser_round = 'loser_round'
    loser_semi_final = 'loser_semi_final'
    loser_final = 'loser_final'
    grand_final = 'grand_final'
    grand_final_reset = 'grand_final_reset'


WINNER_BRACKET_KINDS = frozenset(
    {
        MatchKind.winner_round,
        MatchKind.winner_semi_final,
        MatchKind.winner_final,
    }
)
LOSER_BRACKET_KINDS = frozenset(
    {
        MatchKind.loser_round,
        MatchKind.loser_semi_final,
        MatchKind.loser_final,
    }
)
GRAND_FINAL_KINDS = frozenset(
    {MatchKind.grand_final, MatchKind.grand_final_reset}
)


@dataclass(frozen=True, kw_only=True)
class ParsedMatchLabel:
    kind: MatchKind
    number: int | None = None
    round_no: int | None = None


_KIND_BY_BASE = {
    'Final': MatchKind.final,
    'Semi': MatchKind.semi_final,
    'Semi-Final': MatchKind.semi_final,
    'Consolation Final': MatchKind.third_place,
    'Quali': MatchKind.qualification,
    'WB': MatchKind.winner_round,
    'WB Semi': MatchKind.winner_semi_final,
    'WB Final': MatchKind.winner_final,
    'LB': MatchKind.loser_round,
    'LB Semi': MatchKind.loser_semi_final,
    'LB Final': MatchKind.loser_final,
    'Grand Final': MatchKind.grand_final,
    'Double Grand Final': MatchKind.grand_final_reset,
}

_LABEL_PATTERN = re.compile(r'^(?P<base>.+?)(?: #(?P<number>\d+))?$')
_QUALI_ROUND_PATTERN = re.compile(r'^Quali (?P<round_no>\d+)$')


def parse_match_label(label: str | None) -> ParsedMatchLabel:
    """Split an internal label into kind and number.

    Unknown labels (e.g. "M #3") are plain matches.
    """
    match = _LABEL_PATTERN.match(label or '')
    if match is None:
        return ParsedMatchLabel(kind=MatchKind.match)

    base = match['base']
    number = int(match['number']) if match['number'] else None

    kind = _KIND_BY_BASE.get(base)
    if kind is not None:
        return ParsedMatchLabel(kind=kind, number=number)

    quali_round = _QUALI_ROUND_PATTERN.match(base)
    if quali_round is not None:
        return ParsedMatchLabel(
            kind=MatchKind.qualification,
            number=number,
            round_no=int(quali_round['round_no']),
        )

    return ParsedMatchLabel(kind=MatchKind.match, number=number)


def get_match_kind(label: str | None) -> MatchKind:
    return parse_match_label(label).kind


def get_match_kind_name(label: str | None) -> str:
    """Return the kind as a string, for templates and the API."""
    return get_match_kind(label).value


# The English texts equal the internal labels, so the English
# interface stays as it was.
_SINGLE_TEXT_FACTORIES = {
    MatchKind.final: lambda: gettext('Final'),
    MatchKind.third_place: lambda: gettext('Third place match'),
    MatchKind.qualification: lambda: gettext('Quali'),
    MatchKind.winner_final: lambda: gettext('WB Final'),
    MatchKind.loser_final: lambda: gettext('LB Final'),
    MatchKind.grand_final: lambda: gettext('Grand Final'),
    MatchKind.grand_final_reset: lambda: gettext('Double Grand Final'),
    MatchKind.semi_final: lambda: gettext('Semi-Final'),
}

_NUMBERED_TEXT_FACTORIES = {
    MatchKind.final: lambda n: gettext('Final #%(number)s', number=n),
    MatchKind.semi_final: lambda n: gettext('Semi #%(number)s', number=n),
    MatchKind.qualification: lambda n: gettext('Quali #%(number)s', number=n),
    MatchKind.winner_round: lambda n: gettext('WB #%(number)s', number=n),
    MatchKind.winner_semi_final: lambda n: gettext(
        'WB Semi #%(number)s', number=n
    ),
    MatchKind.winner_final: lambda n: gettext('WB Final #%(number)s', number=n),
    MatchKind.loser_round: lambda n: gettext('LB #%(number)s', number=n),
    MatchKind.loser_semi_final: lambda n: gettext(
        'LB Semi #%(number)s', number=n
    ),
    MatchKind.loser_final: lambda n: gettext('LB Final #%(number)s', number=n),
    MatchKind.grand_final: lambda n: gettext(
        'Grand Final #%(number)s', number=n
    ),
}


def display_match_label(label: str | None) -> str:
    """Return the translated label to show for an internal label."""
    if not label:
        return label or ''

    parsed = parse_match_label(label)
    if parsed.round_no is not None:
        return _display_qualification_round(parsed)

    if parsed.number is None:
        factory = _SINGLE_TEXT_FACTORIES.get(parsed.kind)
        return factory() if factory is not None else label

    numbered_factory = _NUMBERED_TEXT_FACTORIES.get(parsed.kind)
    if numbered_factory is None:
        return label
    return numbered_factory(parsed.number)


def _display_qualification_round(parsed: ParsedMatchLabel) -> str:
    if parsed.number is None:
        return gettext('Quali %(round_no)s', round_no=parsed.round_no)
    return gettext(
        'Quali %(round_no)s #%(number)s',
        round_no=parsed.round_no,
        number=parsed.number,
    )
