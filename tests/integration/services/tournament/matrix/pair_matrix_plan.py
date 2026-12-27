"""
The plan of the concurrent pairs over every action: which pairs
run together, in which situation, and which pairs cannot meet.

The actions of this branch are its writing routes (the party table and
the situation table of the state tables), the timer task and the command that
runs it (`run-tournament-timers`). The situations an action is allowed
in come from the target tables: the cells with `allowed`, per
situation the first variant of the table that is allowed there. A
party action is allowed in every situation (its table knows no
other), the command wherever the timer is.

A pair runs in the first situation of `PREFERENCE` both actions are
allowed in. A pair without such a situation cannot run at the same
time with both allowed: in any state at most one of the two passes
its state check, and what the other one does then is one of the two
orders – it checks before the first one commits (refused, as alone)
or after it (as one after the other). Such a pair is counted with its
reason (`EXCLUSION_REASONS`), not left out.

The actions of the notification branch (subscriptions, Discord,
broadcast, forum images; their outboxes and commands) are not in this
branch; their pairs belong to its own matrix.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

from .state_targets import ALLOWED, load_rows


HERE = Path(__file__).parent
PARTY = 'party'
TIMER = 'timer.resolve_pending_confirmations'
COMMAND = 'command.run_tournament_timers'
DRAFTS = frozenset(
    {
        'draft_reg_closed',
        'draft_reg_open',
        'draft_reg_deadline_passed',
        'draft_checkin_open',
    }
)
CHECKIN_OPEN = frozenset({'draft_checkin_open', 'live_checkin_open'})
PREFERENCE = (
    'live_playing',
    'draft_reg_open',
    'draft_checkin_open',
    'live_checkin_open',
    'live_before_checkin',
    'live_checkin_closed_not_drawn',
    'live_all_matches_done',
    'draft_reg_closed',
    'draft_reg_deadline_passed',
    'closed',
    'canceled',
)
SITUATIONS = frozenset(PREFERENCE)
# A pair of only party actions needs no tournament in a situation.
PARTY_SITUATION = 'draft_reg_open'


@dataclass(frozen=True, kw_only=True)
class MatrixAction:
    name: str
    kind: str  # `party`, `situation`, `timer`, `command`
    variants: dict  # situation → variant of the target table

    @property
    def situations(self) -> frozenset:
        return frozenset(self.variants)


def matrix_actions() -> dict[str, MatrixAction]:
    actions = {}
    for row in load_rows('state_party_action'):
        name = row['action']
        if name not in actions and row['expected'] == ALLOWED:
            variants = dict.fromkeys(SITUATIONS, row['variant'])
            actions[name] = MatrixAction(
                name=name, kind=PARTY, variants=variants
            )
    variants: dict[str, dict] = {}
    for row in load_rows('state_situation_action'):
        found = variants.setdefault(row['action'], {})
        if row['expected'] == ALLOWED:
            found.setdefault(row['state'], row['variant'])
    for name, found in variants.items():
        kind = 'timer' if name == TIMER else 'situation'
        actions[name] = MatrixAction(name=name, kind=kind, variants=found)
    actions[COMMAND] = MatrixAction(
        name=COMMAND, kind='command', variants=dict(variants[TIMER])
    )
    return dict(sorted(actions.items()))


def inventory_actions() -> set[str]:
    """The writing routes, timer tasks and commands of the inventory,
    named like the target tables do."""
    inventory = json.loads(
        (HERE / 'inventory_core.json').read_text(encoding='utf-8')
    )
    names = {
        f'{route["app"]}.{route["endpoint"].split(".", 1)[1]}'
        for route in inventory['routes']
        if route['method'] != 'GET'
    }
    names |= {f'timer.{name}' for name in inventory['timer_tasks']}
    names |= {
        'command.' + name.replace('-', '_') for name in inventory['commands']
    }
    return names


@dataclass(frozen=True, kw_only=True)
class Pair:
    situation: str
    first: str
    second: str

    @property
    def id(self) -> str:
        return f'{self.situation}.{self.first}+{self.second}'


@dataclass(frozen=True, kw_only=True)
class Exclusion:
    first: str
    second: str
    reason: str


def plan() -> tuple[list[Pair], list[Exclusion]]:
    """Every pair of actions (and every action with itself): run in a
    situation, or excluded with a reason."""
    actions = matrix_actions()
    names = list(actions)
    pairs, exclusions = [], []
    for index, first in enumerate(names):
        for second in names[index:]:
            a, b = actions[first], actions[second]
            common = a.situations & b.situations
            if not common:
                reason = exclusion_reason(a.situations, b.situations)
                exclusions.append(
                    Exclusion(first=first, second=second, reason=reason)
                )
                continue
            situation = _situation(a, b, common)
            pairs.append(Pair(situation=situation, first=first, second=second))
    return pairs, exclusions


def _situation(a: MatrixAction, b: MatrixAction, common) -> str:
    if a.kind == PARTY and b.kind == PARTY:
        return PARTY_SITUATION
    return next(name for name in PREFERENCE if name in common)


# --- reasons ------------------------------------------------------------------------

EXCLUSION_REASONS = {
    'draft_vs_live': (
        'one only in a draft (deleting also when canceled), the other only '
        'once the tournament is live (publishing in between is an action '
        'of its own)'
    ),
    'checkin_window': (
        'one only while the check-in window is open, the other only '
        'without an open window (before it, after it, or with matches)'
    ),
    'playing_vs_done': (
        'one only while matches are open, the other only when all '
        'matches are done (the last result in between)'
    ),
    'not_drawn_vs_drawn': (
        'one only before the draw in a tournament with a check-in window, '
        'the other only without a window or with drawn matches'
    ),
    'end_state': (
        'one only in a canceled or closed tournament, the other never there'
    ),
}


def exclusion_reason(first: frozenset, second: frozenset) -> str:
    for check, reason in _EXCLUSION_CHECKS:
        if check(first, second) or check(second, first):
            return reason
    if first <= {'canceled', 'closed'} or second <= {'canceled', 'closed'}:
        return 'end_state'
    return 'not_drawn_vs_drawn'


def _draft_vs_live(a: frozenset, b: frozenset) -> bool:
    within_drafts = a.issubset(DRAFTS | {'canceled'})
    if not within_drafts or b & DRAFTS:
        return False
    return a <= DRAFTS or not b & {'canceled'}


def _checkin_window(a: frozenset, b: frozenset) -> bool:
    return a <= CHECKIN_OPEN and not b & CHECKIN_OPEN


def _playing_vs_done(a: frozenset, b: frozenset) -> bool:
    return a == {'live_all_matches_done'} and 'live_playing' in b


_EXCLUSION_CHECKS = (
    (_draft_vs_live, 'draft_vs_live'),
    (_checkin_window, 'checkin_window'),
    (_playing_vs_done, 'playing_vs_done'),
)
