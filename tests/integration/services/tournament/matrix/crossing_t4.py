"""
Crossing, subspace T4: playing through, ranking and closing, then the
pages of the site per format.

Four blocks, each crossed in full:

1.  every valid core × every number of participants from 2 to 64 and
    the boundary numbers up to 512 × every result pattern (favorite,
    underdog, three fixed random orders), without incidents;
2.  every core × its boundary numbers (layer A) × every incident
    (walkover, result deleted and entered again – a Swiss correction in
    Swiss stages –, withdrawn before the start, removed before and after
    an own match, disqualified, canceled) with the favorite pattern;
3.  every core × 8 participants × coins (each way of paying × each
    refund rule) × every way of leaving (withdrawn, removed before and
    after an own match, disqualified): coins against the progress of
    play, the coupling the separation proof B1 expects;
4.  every core × 8 teams of two × no dropout and every way of leaving,
    with the registration deadline and the roster lock passed before
    the start (`deadlines_passed`): B1 found both read after the
    registration (the registration state on the pages, the checks
    before a change of the roster), so they are a dimension here. Every
    other case has neither set.

Round robin formats with one group of everybody (league) are played
up to 128 participants: at 512 the single stage has 130,816 matches.
Their structure above that is checked in T2a and T2b.

A known cost: every result makes the system look at every open match
of the stage for byes to advance, with one query of its slots per
match (`result_reporting_sides.py` calls
`match_advancement.auto_advance_byes`, lines 89-133), so playing
through grows with the square of the matches: a league of 64 takes
about an hour, of 128 most of a day. These heavy cases (`is_heavy`)
can be run apart from the others (`HEAVY_VARIABLE`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from functools import cache
from itertools import product

from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    RegistrationMode,
    StageType,
)

from .cases import (
    Case,
    CANCELED,
    default_switches,
    DISQUALIFIED,
    NO_DROPOUT,
    REDO,
    REMOVED_AFTER_OWN_MATCH,
    REMOVED_BEFORE_OWN_MATCH,
    WALKOVER,
    WITHDRAWN_BEFORE_START,
    with_switches,
)
from .crossing import CrossCase, numbered
from .driver_patterns import FAVORITE, PATTERNS
from .expectations import fits_plan, participant_counts
from .formats import Core, valid_cores


BOUNDARY_COUNTS = (65, 127, 128, 129, 255, 256, 257, 511, 512)
ALL_COUNTS = (*range(2, 65), *BOUNDARY_COUNTS)
LARGE_FIELD_LIMIT = 128
INCIDENTS = (
    ('course', WALKOVER),
    ('course', REDO),
    ('dropout', WITHDRAWN_BEFORE_START),
    ('dropout', REMOVED_BEFORE_OWN_MATCH),
    ('dropout', REMOVED_AFTER_OWN_MATCH),
    ('dropout', DISQUALIFIED),
    ('dropout', CANCELED),
)
LEAVING = (
    WITHDRAWN_BEFORE_START,
    REMOVED_BEFORE_OWN_MATCH,
    REMOVED_AFTER_OWN_MATCH,
    DISQUALIFIED,
)
COINS = tuple(
    (charge, refund) for charge in CoinChargeMode for refund in CoinRefundPolicy
)
COIN_COUNT = 8


HEAVY_VARIABLE = 'TOURNAMENT_T4_HEAVY'  # `skip` or `only`
HEAVY_LEAGUE_COUNT = 32


def is_heavy(case: CrossCase) -> bool:
    """A league of more than 32, or more than 128 participants."""
    count = case['count']
    if StageType.league in case['core'].stage_types:
        return count > HEAVY_LEAGUE_COUNT
    return count > LARGE_FIELD_LIMIT


def counts_for(core: Core) -> tuple[int, ...]:
    if StageType.league in core.stage_types:
        return tuple(n for n in ALL_COUNTS if n <= LARGE_FIELD_LIMIT)
    # A plan without a preliminary takes no more than its main stage.
    return tuple(n for n in ALL_COUNTS if fits_plan(core, n))


def _rows():
    yield from _pattern_rows()
    yield from _incident_rows()
    yield from _coin_rows()
    yield from _deadline_rows()


def _pattern_rows():
    for core in valid_cores():
        for count, pattern in product(counts_for(core), PATTERNS):
            yield {
                'block': 'patterns', 'core': core, 'count': count,
                'pattern': pattern,
            }  # fmt: skip


def _incident_rows():
    for core in valid_cores():
        for count, (name, value) in product(
            participant_counts(core), INCIDENTS
        ):
            yield {
                'block': 'incidents', 'core': core, 'count': count,
                'pattern': FAVORITE, name: value,
            }  # fmt: skip


def _coin_rows():
    for core, coins, leaving in product(valid_cores(), COINS, LEAVING):
        yield {
            'block': 'coins', 'core': core, 'count': COIN_COUNT,
            'pattern': FAVORITE, 'coins': coins, 'dropout': leaving,
        }  # fmt: skip


def _deadline_rows():
    for core, leaving in product(valid_cores(), (NO_DROPOUT, *LEAVING)):
        yield {
            'block': 'deadlines', 'core': core, 'count': COIN_COUNT,
            'pattern': FAVORITE, 'dropout': leaving,
            'deadlines_passed': True,
        }  # fmt: skip


@cache
def t4_cases() -> tuple[CrossCase, ...]:
    return numbered('T4', _rows())


def lifecycle_case(case: CrossCase) -> Case:
    """The lifecycle the existing driver plays for this case (layer
    `T4`). The coin block registers teams of two, so that both ways of
    paying differ, the deadline block so that the roster lock applies."""
    core = case['core']
    base = Case(
        layer='T4', core=core, count=case['count'],
        switches=default_switches(core),
    )  # fmt: skip
    changes = {'pattern': case['pattern']}
    for name in ('course', 'dropout', 'coins', 'deadlines_passed'):
        if case.get(name) is not None:
            changes[name] = case[name]
    if case['block'] in {'coins', 'deadlines'}:
        from .cases import Entry

        changes['entry'] = Entry(mode=RegistrationMode.team, team_size=2)
    return with_switches(base, **changes)
