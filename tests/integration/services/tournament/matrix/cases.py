"""
The cases of the matrix.

Layer A: every valid format core × every boundary number of
participants, with the default switches (complete).
Layer B: the switches (they act per registration or per match, not on
the structure) so that every pair of values, and every core with every
switch value, occurs at least once.
Layer C (nightly): every triple of switch values.

The switches and their values:

-   entry: solo, or a team of size 2 or 5 with 0 or 1 substitutes (one
    team registration mode).
- report mode: the four result report modes.
- check-in: off; on, everybody checks in; on, one entrant misses it.
- coins: off; on × who pays × refund policy.
-   dropout: nobody drops out; one entrant withdraws before the start;
    is removed after the start without an own match; is removed after
    the first round of the first stage; is disqualified after the start;
    the tournament is canceled after the first played match.
-   course: how one match of the tournament is played (agreed, walkover,
    conflicting reports, deadline passed, dispute, result deleted and
    entered again); all other matches are agreed.
- match for third place: on, off (single elimination only).
- a team that never gets ready: no, yes (teams only).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import cache

from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.result_report_mode import (
    RESULT_REPORT_MODE_ADMIN_ONLY,
    RESULT_REPORT_MODE_BOTH_MUST_CONFIRM,
    RESULT_REPORT_MODES,
)

from .covering import build_covering_rows, Parameter, Row
from .expectations import (
    participant_counts,
    smallest_group_preliminary_count,
)
from .formats import BUILDER, Core, MAIN_STAGE_SIZE, valid_cores


# The team registration mode (there is one).
TEAM_MODE = RegistrationMode.team


@dataclass(frozen=True, kw_only=True, order=True)
class Entry:
    """How the entrants register: alone, or as teams of a size."""

    mode: RegistrationMode = RegistrationMode.solo
    team_size: int = 1
    substitutes: int = 0

    @property
    def is_team(self) -> bool:
        return self.mode != RegistrationMode.solo

    @property
    def id(self) -> str:
        if not self.is_team:
            return self.mode.value
        return f'{self.mode.value}{self.team_size}s{self.substitutes}'


SOLO = Entry()
ENTRIES = (
    SOLO,
    *(
        Entry(mode=TEAM_MODE, team_size=size, substitutes=substitutes)
        for size in (2, 5)
        for substitutes in (0, 1)
    ),
)

# Check-in
CHECKIN_OFF = 'off'
CHECKIN_ALL = 'all'
CHECKIN_SOME_MISSED = 'missed'

COINS_OFF = 'off'

# Dropout of one entrant
NO_DROPOUT = 'none'
WITHDRAWN_BEFORE_START = 'withdrawn'
REMOVED_BEFORE_OWN_MATCH = 'removed_unplayed'
REMOVED_AFTER_OWN_MATCH = 'removed_played'
DISQUALIFIED = 'disqualified'
CANCELED = 'canceled'
DROPOUTS = (
    NO_DROPOUT,
    WITHDRAWN_BEFORE_START,
    REMOVED_BEFORE_OWN_MATCH,
    REMOVED_AFTER_OWN_MATCH,
    DISQUALIFIED,
    CANCELED,
)

# How the matches are played (one match per tournament gets the course,
# all other matches are played without incidents)
AGREE = 'agree'
WALKOVER = 'walkover'
CONFLICT = 'conflict'
DEADLINE = 'deadline'
DISPUTE = 'dispute'
REDO = 'redo'
COURSES = (AGREE, WALKOVER, CONFLICT, DEADLINE, DISPUTE, REDO)


@dataclass(frozen=True, kw_only=True)
class Switches:
    entry: Entry = SOLO
    report_mode: str = RESULT_REPORT_MODE_BOTH_MUST_CONFIRM
    checkin: str = CHECKIN_OFF
    coins: str | tuple[CoinChargeMode, CoinRefundPolicy] = COINS_OFF
    dropout: str = NO_DROPOUT
    course: str = AGREE
    consolation: bool = True
    not_ready_team: bool = False
    # Who wins the matches played without incident (`driver_patterns`).
    pattern: str = 'first'
    # How the admin seeds the ready entrants (`driver_entry`).
    seeding: str = 'full'
    # Registration deadline and roster lock set, and both passed before
    # the tournament goes live (`driver_entry.pass_deadlines`).
    deadlines_passed: bool = False

    @property
    def id(self) -> str:
        coins = (
            'nocoins'
            if self.coins == COINS_OFF
            else f'coins_{self.coins[0].value}_{self.coins[1].value}'
        )
        parts = [
            self.entry.id,
            self.report_mode,
            f'checkin_{self.checkin}',
            coins,
            f'drop_{self.dropout}',
            self.course,
            'p3' if self.consolation else 'nop3',
        ]
        if self.not_ready_team:
            parts.append('notready')
        if self.pattern != 'first':
            parts.append(self.pattern)
        if self.seeding != 'full':
            parts.append(f'seed_{self.seeding}')
        if self.deadlines_passed:
            parts.append('deadlines_passed')
        return '-'.join(parts)


@dataclass(frozen=True, kw_only=True)
class Case:
    layer: str
    core: Core
    count: int
    switches: Switches = field(default_factory=Switches)

    @property
    def id(self) -> str:
        base = f'{self.layer}-{self.core.id}-n{self.count}'
        if self.layer == 'A':
            return base
        return f'{base}-{self.switches.id}'

    @property
    def playing_count(self) -> int:
        """The entrants that are ready and checked in when the first
        stage gets generated."""
        count = self.count
        if self.switches.checkin == CHECKIN_SOME_MISSED:
            count -= 1
        if self.switches.dropout == WITHDRAWN_BEFORE_START:
            count -= 1
        return count

    @property
    def is_short(self) -> bool:
        """Part of the short version (marker `tournament_matrix_short`)."""
        return self.layer == 'A' and self.count in {
            MAIN_STAGE_SIZE,
            MAIN_STAGE_SIZE + 1,
        }


def default_switches(core: Core) -> Switches:
    if core.mode == TournamentMode.ffa:
        return Switches(report_mode=RESULT_REPORT_MODE_ADMIN_ONLY)
    return Switches()


@cache
def layer_a_cases() -> tuple[Case, ...]:
    return tuple(
        Case(
            layer='A',
            core=core,
            count=count,
            switches=default_switches(core),
        )
        for core in valid_cores()
        for count in participant_counts(core)
    )


# --- switches ---------------------------------------------------------


def _coin_values() -> list:
    return [COINS_OFF] + [
        (charge_mode, refund_policy)
        for charge_mode in CoinChargeMode
        for refund_policy in CoinRefundPolicy
    ]


def switch_parameters() -> list[Parameter]:
    return [
        Parameter(name='core', values=valid_cores()),
        Parameter(name='entry', values=list(ENTRIES)),
        Parameter(name='report_mode', values=sorted(RESULT_REPORT_MODES)),
        Parameter(
            name='checkin',
            values=[CHECKIN_OFF, CHECKIN_ALL, CHECKIN_SOME_MISSED],
        ),
        Parameter(name='coins', values=_coin_values()),
        Parameter(name='dropout', values=list(DROPOUTS)),
        Parameter(name='course', values=list(COURSES)),
        Parameter(name='consolation', values=[True, False]),
        Parameter(name='not_ready_team', values=[False, True]),
    ]


def is_allowed(row: Row) -> bool:
    """Rule out combinations that cannot exist (partial rows, too)."""
    return all(rule(row) for rule in _RULES)


def _solo_has_no_team_settings(row: Row) -> bool:
    entry = row.get('entry')
    if entry is None or entry.is_team:
        return True
    coins = row.get('coins', COINS_OFF)
    return not row.get('not_ready_team', False) and (
        coins == COINS_OFF or coins[0] == CoinChargeMode.captain_only
    )


def _ffa_is_reported_by_admins(row: Row) -> bool:
    core = row.get('core')
    if core is None or core.mode != TournamentMode.ffa:
        return True
    return row.get('report_mode', RESULT_REPORT_MODE_ADMIN_ONLY) == (
        RESULT_REPORT_MODE_ADMIN_ONLY
    )


def _confirmation_courses_need_confirmation(row: Row) -> bool:
    if row.get('course') not in {CONFLICT, DEADLINE}:
        return True
    core = row.get('core')
    if core is not None and core.mode == TournamentMode.ffa:
        return False
    return row.get('report_mode', RESULT_REPORT_MODE_BOTH_MUST_CONFIRM) == (
        RESULT_REPORT_MODE_BOTH_MUST_CONFIRM
    )


def _third_place_switch_needs_single_elimination(row: Row) -> bool:
    core = row.get('core')
    if row.get('consolation', True) or core is None:
        return True
    return StageType.single_elimination in core.stage_types


_RULES = (
    _solo_has_no_team_settings,
    _ffa_is_reported_by_admins,
    _confirmation_courses_need_confirmation,
    _third_place_switch_needs_single_elimination,
)


def typical_count(core: Core) -> int:
    """The number of participants for layers B and C: with byes, and
    large enough for a needed preliminary (one entrant may miss the
    check-in and one may withdraw)."""
    if core.source == BUILDER and core.prelim == StageType.round_robin_groups:
        return smallest_group_preliminary_count(MAIN_STAGE_SIZE) + 2
    if core.source == BUILDER and core.prelim is not None:
        return MAIN_STAGE_SIZE + 3
    return 6


def _row_to_case(layer: str, row: Row) -> Case:
    core = row['core']
    switches = Switches(
        **{name: value for name, value in row.items() if name != 'core'}
    )
    return Case(
        layer=layer, core=core, count=typical_count(core), switches=switches
    )


@cache
def layer_b_cases() -> tuple[Case, ...]:
    rows = build_covering_rows(switch_parameters(), 2, is_allowed)
    return tuple(_row_to_case('B', row) for row in rows)


@cache
def layer_c_cases() -> tuple[Case, ...]:
    rows = build_covering_rows(switch_parameters(), 3, is_allowed)
    return tuple(_row_to_case('C', row) for row in rows)


def with_switches(case: Case, **changes) -> Case:
    return replace(case, switches=replace(case.switches, **changes))
