"""
Known deviations of the engines from the user guide in the subspace
T2a of the crossing, by finding.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import StageType

from .crossing import CrossCase
from .crossing_known import KnownCrossDeviation


def _groups_of_two_odd(case: CrossCase) -> bool:
    if case['type'] != StageType.round_robin_groups:
        return False
    group_size = dict(case['settings']).get('group_size')
    return group_size == 2 and case['count'] % 2 == 1


KNOWN_T2A_DEVIATIONS: list[KnownCrossDeviation] = [
    KnownCrossDeviation(
        finding='odd-groups-of-two',
        summary='groups of size 2 with an odd number of participants: '
        'the last group gets three participants, more than the group '
        'size the guide calls the most a group gets (formats.rst '
        '"Round robin in groups")',
        applies=_groups_of_two_odd,
        pattern=r'meet across groups$|^\d+ pairings, expected \d+$',
    ),
]
