"""
Crossing, subspace T5: cells whose world does not come about with a stage
type, so the cell does not apply to the type.

The cells of the state and permission tables were written for a single elimination stage
of two players in a duel tournament. With some types, the step a cell
takes or the situation it needs does not exist in that form; the cell
is then not applicable to the type (counted in the result book with the
premise), not a deviation of the code. Each premise names the types and
the violation it stands for, as narrowly as the outcome allows; every
other violation stays one. A known deviation of the state and permission tables that does
not occur with a type (`NARROWER_FINDINGS`) leaves the cell meeting its
target.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from byceps.services.tournament.models import StageType

from .crossing_types import NOT_APPLICABLE
from .state_known import message_pattern


@dataclass(frozen=True, kw_only=True)
class TypePremise:
    summary: str
    types: frozenset[StageType]
    pattern: str  # regular expression for the violation


_FREE_FOR_ALL = frozenset(
    {
        StageType.ffa_simple,
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    }
)
_WITHOUT_FED_SLOTS = frozenset(
    {StageType.league, StageType.round_robin_groups, StageType.swiss}
)
# The messages of a duel result posted for a free-for-all match.
_ENTER_FOR_EVERY_SLOT = (
    'Please enter an in-game placement for every occupied slot.',
    'Please enter a kill count for every occupied slot.',
    'Please enter points for every occupied slot.',
)
_WITH_SUCCESSORS_OR_SWISS = frozenset(
    {
        StageType.double_elimination,
        StageType.swiss,
    }
)

PREMISES = (
    TypePremise(
        summary=(
            'the cell posts a duel stage type, which the stage form of a '
            'free-for-all tournament does not offer ("Not a valid choice")'
        ),
        types=_FREE_FOR_ALL,
        pattern=(
            r'admin\.(stage_create|stage_update|structure_create) '
            r'\[.*got forbidden'
        ),
    ),
    TypePremise(
        summary=(
            'the cell builds a structure of the other mode, which for a '
            'tournament of a free-for-all type is its own mode'
        ),
        types=_FREE_FOR_ALL,
        pattern=(
            r'admin\.structure_create \[template of the other mode'
            r'.*got allowed$'
        ),
    ),
    TypePremise(
        summary='the type has no slot fed by an earlier match',
        types=_WITHOUT_FED_SLOTS,
        pattern=(
            r'admin\.match_slot_set \[slot fed by an earlier match\] '
            r'.*got allowed$'
        ),
    ),
    TypePremise(
        summary=(
            'the cell posts a duel result; a free-for-all match takes '
            'placings, entered by admins (match table, `admins_enter_results`)'
        ),
        types=_FREE_FOR_ALL,
        pattern=(
            r'(admin\.match_set_result \[new result\] .*other message: (?:'
            + '|'.join(map(message_pattern, _ENTER_FOR_EVERY_SLOT))
            + ')'
            + r'|site\.report_match_result .*other message: '
            + message_pattern('FFA results are entered in the admin area only.')
            + ')'
        ),
    ),
    TypePremise(
        summary=(
            'the match of the cell has a played successor, or is a Swiss '
            'match; the match table gives the outcome '
            '(`successor_has_result`, `swiss_results_cannot_be_deleted`)'
        ),
        types=_WITH_SUCCESSORS_OR_SWISS,
        pattern=(
            r'admin\.match_(set_result \[correction of an existing '
            r'result\]|delete_result \[\]) .*got forbidden'
        ),
    ),
    TypePremise(
        summary=(
            'the cell draws without the match count per round a FlatOut 2 '
            'stage asks for'
        ),
        types=frozenset({StageType.ffa_flatout2_single_elimination}),
        pattern=r'admin\.stage_generate \[.*got forbidden$',
    ),
)


# Known deviations of the state and permission tables that do not occur
# with a type, as the target says (finding, type → why); the cell then
# meets its target.
NARROWER_FINDINGS: dict[tuple[str, StageType], str] = {}
_NO_LONGER = re.compile(
    r'known finding no longer occurs, remove the rule: (\w+)'
)


def judge_for_type(stage_type: StageType, violation: str):
    """The outcome a violation stands for with the type, and why: `not
    applicable` for a premise the type does not meet, `ok` for a known
    deviation that does not occur with the type; `None` otherwise."""
    for premise in PREMISES:
        if stage_type in premise.types and re.search(
            premise.pattern, violation
        ):
            return NOT_APPLICABLE, premise.summary
    match = _NO_LONGER.search(violation)
    if match is not None:
        why = NARROWER_FINDINGS.get((match.group(1), stage_type))
        if why is not None:
            return 'ok', why
    return None
