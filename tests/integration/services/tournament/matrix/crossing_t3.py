"""
Crossing, subspace T3: every action on a match in every match state and
report mode (the target table of the state tables, `state_match_action`), with
every stage type of the family the cell was written for.

The state tables play each family with one type (`FAMILY_STAGE_TYPES`); T3 adds
the other types of the family: double elimination with one and with
two grand finals for the knockout family, groups for the table family
and the simple free-for-all for the free-for-all family. Swiss and
FlatOut 2 have one type each and are fully covered by the state tables.

Not crossed (see the report of the crossing): solo against team. The worlds
of the state tables build solo participants; the team side of an action is
covered by the permission matrix and by T1.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from functools import cache

from byceps.services.tournament.models import StageType

from .crossing import CrossCase, grand_final_key, numbered
from .formats import type_variants
from .state_targets import load_rows


OTHER_TYPES = {
    'ko': type_variants([StageType.double_elimination]),
    'table': type_variants([StageType.round_robin_groups]),
    'ffa': type_variants([StageType.ffa_simple]),
}
TABLE = 'state_match_action'
# A simple free-for-all stage is one match with all its participants
# (formats.rst "FFA Simple"): it never waits for participants and has
# no successor, so these states do not exist for it.
STATES_WITHOUT = {
    StageType.ffa_simple: frozenset({'pending', 'completed_successor_played'}),
}


def family_of(row: dict) -> str | None:
    parts = row['state'].split('|')
    return parts[2] if len(parts) == 3 else None


def _rows():
    for row in load_rows(TABLE):
        for stage_type, grand_final in OTHER_TYPES.get(family_of(row), ()):
            if row['state'].split('|')[0] in STATES_WITHOUT.get(stage_type, ()):
                continue
            yield {'cell': row['cell'], 'type': stage_type} | grand_final_key(
                stage_type, grand_final
            )


@cache
def t3_cases() -> tuple[CrossCase, ...]:
    return numbered('T3', _rows())


@cache
def rows_by_cell() -> dict[str, dict]:
    return {row['cell']: row for row in load_rows(TABLE)}
