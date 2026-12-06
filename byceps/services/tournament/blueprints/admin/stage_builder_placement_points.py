"""
byceps.services.tournament.blueprints.admin.stage_builder_placement_points
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The placement-to-points scheme of FFA stages as entered in the stage
form, one rule per line (see `stage_builder_helpers`).

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import re

from flask_babel import gettext

from byceps.util.result import Err, Ok, Result


# A line is "[Platz [#]]<place>[-<place>] [=|:|->] <points> [Punkte|pts]".
PLACEMENT_POINTS_LINE_PREFIX_PATTERN = re.compile(
    r'^platz\s*#?\s*', re.IGNORECASE
)
PLACEMENT_POINTS_LINE_SUFFIX_PATTERN = re.compile(
    r'\s*(?:punkte?|pts?)$', re.IGNORECASE
)
PLACEMENT_POINTS_LINE_PATTERN = re.compile(
    r'(\d+)(?:\s*-\s*(\d+))?\s*(?:=|:|->)?\s*(\d+)'
)


def parse_ffa_placement_points_text(
    raw_text: str | None,
) -> Result[list[dict], str]:
    normalized_text = (raw_text or '').strip()
    if not normalized_text:
        return Err(
            gettext(
                'Please specify a placement-to-points scheme for this FFA format.'
            )
        )

    rules_result = _parse_lines(normalized_text)
    if rules_result.is_err():
        return rules_result

    rules = rules_result.unwrap()
    if not rules:
        return Err(
            gettext(
                'Please specify at least one placement-to-points rule for this FFA format.'
            )
        )

    rules.sort(key=lambda item: (item['from_place'], item['to_place']))

    if _have_overlapping_places(rules):
        return Err(
            gettext('Placement ranges in the FFA scheme must not overlap.')
        )

    return Ok(rules)


def _parse_lines(normalized_text: str) -> Result[list[dict], str]:
    rules = []
    for line_no, raw_line in enumerate(normalized_text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        rule_result = _parse_line(line, line_no)
        if rule_result.is_err():
            return Err(rule_result.unwrap_err())

        rules.append(rule_result.unwrap())

    return Ok(rules)


def _match_line(line: str) -> re.Match[str] | None:
    line = PLACEMENT_POINTS_LINE_PREFIX_PATTERN.sub('', line, count=1)
    line = PLACEMENT_POINTS_LINE_SUFFIX_PATTERN.sub('', line, count=1)
    return PLACEMENT_POINTS_LINE_PATTERN.fullmatch(line)


def _parse_line(line: str, line_no: int) -> Result[dict, str]:
    match = _match_line(line)
    if match is None:
        return Err(
            gettext(
                'Invalid placement-to-points scheme in line %(line_no)s.',
                line_no=line_no,
            )
        )

    from_place = int(match.group(1))
    to_place = int(match.group(2) or match.group(1))
    points = int(match.group(3))

    error = _get_rule_error(from_place, to_place, points, line_no)
    if error is not None:
        return Err(error)

    return Ok(
        {
            'from_place': from_place,
            'to_place': to_place,
            'points': points,
        }
    )


def _get_rule_error(
    from_place: int, to_place: int, points: int, line_no: int
) -> str | None:
    if from_place < 1 or to_place < 1:
        return gettext(
            'Placements in line %(line_no)s must be 1 or higher.',
            line_no=line_no,
        )
    if to_place < from_place:
        return gettext(
            'The placement range in line %(line_no)s is invalid.',
            line_no=line_no,
        )
    if points < 0 or points > 999:
        return gettext(
            'The points in line %(line_no)s must be between 0 and 999.',
            line_no=line_no,
        )
    return None


def _have_overlapping_places(sorted_rules: list[dict]) -> bool:
    previous_to_place = 0
    for rule in sorted_rules:
        if rule['from_place'] <= previous_to_place:
            return True
        previous_to_place = rule['to_place']
    return False


def get_max_rule_place(placement_points_text: str | None) -> int:
    """Return the highest place covered by the scheme, 0 if it is invalid
    or empty."""
    parsed_rules_result = parse_ffa_placement_points_text(placement_points_text)
    if parsed_rules_result.is_err():
        return 0

    rules = parsed_rules_result.unwrap()
    if not rules:
        return 0

    return max(int(rule['to_place']) for rule in rules)


def get_first_positive_int(candidates: list) -> int | None:
    for candidate in candidates:
        try:
            parsed = int(candidate)
        except TypeError, ValueError:
            continue
        if parsed > 0:
            return parsed

    return None
