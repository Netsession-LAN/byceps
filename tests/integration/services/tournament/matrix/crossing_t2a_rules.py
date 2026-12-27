"""
The expected structure of a generated stage, written down from the
user guide (`docs/features/tournament/formats.rst`) for any number of
participants and any setting value; see `crossing_t2a.py`.

Participants are named by their seed (1 is the best). What the guide
does not fix (e.g. the number of placeholder matches of later rounds,
which of several odd Swiss participants gets the bye) is not checked.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import Counter
import math

from byceps.services.tournament.models import StageType

from .expectations import bracket_size


ROUND_1 = 'round 1'


# "matches with up to eight participants each ..., with 6 to 8
# participants per match in the stage form" (formats.rst)
FLATOUT2_MIN_PLAYERS = 6
FLATOUT2_MAX_PLAYERS = 8
DEFAULT_GROUP_SIZE = 4


def seeds(spec) -> list[int]:
    return [
        slot.participant_id.int
        for slot in spec.slots
        if slot.participant_id is not None
    ]


def _is_first_round(spec) -> bool:
    return all(slot.source_match_no is None for slot in spec.slots)


def structure_violations(stage_type, settings: dict, n: int, specs) -> list:
    refuse = _must_refuse(stage_type, settings, n)
    if specs is None:
        return [] if refuse else ['refused, but the user guide allows it']
    if refuse:
        return [f'generated, but the user guide allows {refuse}']
    return _CHECKS[stage_type](settings, n, specs)


def _must_refuse(stage_type, settings: dict, n: int) -> str | None:
    """The bound the guide sets that the settings or the number of
    participants break, if any."""
    if stage_type == StageType.ffa_flatout2_single_elimination:
        players = int(settings.get('max_players_per_match', 8))
        if players > FLATOUT2_MAX_PLAYERS:
            return f'at most {FLATOUT2_MAX_PLAYERS}'
        if players < FLATOUT2_MIN_PLAYERS:
            return f'at least {FLATOUT2_MIN_PLAYERS}'
    if stage_type == StageType.swiss:
        # "It needs at least as many participants as its threshold
        # ..., and generating with fewer is refused." (formats.rst)
        threshold = int(settings['swiss_threshold'])
        if n < threshold:
            return f'at least {threshold} participants'
    return None


def _once_each(n: int, specs, where: str) -> list[str]:
    seen = Counter(seed for spec in specs for seed in seeds(spec))
    missing = [s for s in range(1, n + 1) if s not in seen]
    twice = sorted(s for s, c in seen.items() if c > 1)
    if not missing and not twice:
        return []
    return [f'{where}: seeds missing {missing[:5]}, twice {twice[:5]}']


# --- knockout -------------------------------------------------------------


def _knockout_first_round(n: int, specs) -> list[str]:
    size = bracket_size(n)
    first = [spec for spec in specs if _is_first_round(spec)]
    violations = _once_each(n, first, 'first round')
    if len(first) != size // 2:
        violations.append(
            f'first round has {len(first)} matches, expected {size // 2}'
        )
    byes = sorted(
        s for spec in first if len(seeds(spec)) == 1 for s in seeds(spec)
    )
    if byes != list(range(1, size - n + 1)):
        violations.append(
            f'byes go to seeds {byes[:6]}, expected the top {size - n} seeds'
        )
    wrong = [
        sorted(seeds(spec))
        for spec in first
        if len(seeds(spec)) == 2 and sum(seeds(spec)) != size + 1
    ]
    if wrong:
        violations.append(
            f'seed {wrong[0][0]} plays seed {wrong[0][1]}, expected seed '
            f'{size + 1 - wrong[0][0]} (seed 1 plays the last seed)'
        )
    return violations


def _single_elimination(settings: dict, n: int, specs) -> list[str]:
    violations = _knockout_first_round(n, specs)
    wanted = bool(settings.get('include_consolation_final', True)) and n >= 4
    third = [
        spec
        for spec in specs
        if any(slot.source_outcome == 'loser' for slot in spec.slots)
    ]
    if len(third) != (1 if wanted else 0):
        violations.append(
            f'{len(third)} matches for third place, expected '
            f'{1 if wanted else 0}'
        )
    rounds = int(math.log2(bracket_size(n)))
    finals = [s for s in specs if s not in third and s.round_no == rounds]
    if max(s.round_no for s in specs) != rounds or len(finals) != 1:
        violations.append(f'no single final in round {rounds}')
    return violations


def _double_elimination(settings: dict, n: int, specs) -> list[str]:
    # Double grand final: an option of the type.
    if settings.get('grand_final') == 'double':
        return _double_grand_final(n, specs)
    return _knockout_first_round(n, specs)


def _double_grand_final(n: int, specs) -> list[str]:
    violations = _knockout_first_round(n, specs)
    last = max(specs, key=lambda spec: spec.match_no)
    sources = {slot.source_match_no for slot in last.slots}
    outcomes = sorted(slot.source_outcome for slot in last.slots)
    if len(sources) != 1 or outcomes != ['loser', 'winner']:
        violations.append(
            'the last match is not the second grand final between the two '
            'participants of the first one'
        )
    return violations


# --- round robin ----------------------------------------------------------


def snake_groups(n: int, group_count: int) -> list[list[int]]:
    groups: list[list[int]] = [[] for _ in range(group_count)]
    for index in range(n):
        block, position = divmod(index, group_count)
        if block % 2 == 1:
            position = group_count - 1 - position
        groups[position].append(index + 1)
    return groups


def _rounds_needed(size: int) -> int:
    return size - 1 if size % 2 == 0 else size


def _round_robin_pairs(groups, round_limit, specs) -> list[str]:
    group_of = {seed: i for i, group in enumerate(groups) for seed in group}
    pairs = Counter(
        frozenset(seeds(spec)) for spec in specs if len(seeds(spec)) == 2
    )
    violations = []
    twice = [sorted(p) for p, c in pairs.items() if c > 1]
    if twice:
        violations.append(
            f'seeds {twice[0]} meet {pairs[frozenset(twice[0])]} times'
        )
    across = [sorted(p) for p in pairs if len({group_of[s] for s in p}) > 1]
    if across:
        violations.append(f'seeds {across[0]} meet across groups')
    expected = sum(
        min(round_limit or _rounds_needed(len(g)), _rounds_needed(len(g)))
        * (len(g) // 2)
        for g in groups
    )
    played = sum(pairs.values())
    if played != expected:
        violations.append(f'{played} pairings, expected {expected}')
    return violations


def _groups(settings: dict, n: int, specs) -> list[str]:
    size = int(settings.get('group_size') or DEFAULT_GROUP_SIZE)
    groups = snake_groups(n, math.ceil(n / size))
    violations = _once_each(n, [s for s in specs if s.round_no == 1], ROUND_1)
    rounds = settings.get('round_count')
    return violations + _round_robin_pairs(groups, rounds, specs)


def _league(settings: dict, n: int, specs) -> list[str]:
    violations = _once_each(n, [s for s in specs if s.round_no == 1], ROUND_1)
    rounds = settings.get('round_count')
    return violations + _round_robin_pairs(
        [list(range(1, n + 1))], rounds, specs
    )


# --- Swiss, free for all --------------------------------------------------


def _swiss(settings: dict, n: int, specs) -> list[str]:
    first = [spec for spec in specs if spec.round_no == 1]
    violations = _once_each(n, first, ROUND_1)
    byes = [spec for spec in first if len(seeds(spec)) == 1]
    if len(byes) != n % 2:
        violations.append(f'{len(byes)} byes in round 1, expected {n % 2}')
    if n % 2 == 0:
        half = n // 2
        wrong = [
            sorted(seeds(spec))
            for spec in first
            if len(seeds(spec)) == 2
            and max(seeds(spec)) - min(seeds(spec)) != half
        ]
        if wrong:
            violations.append(
                f'round 1 pairs seeds {wrong[0]}, expected the upper half '
                'against the lower half'
            )
    rounds = 2 * int(settings['swiss_threshold']) - 1
    last = max(spec.round_no for spec in specs)
    if last != rounds:
        violations.append(f'{last} rounds, expected {rounds}')
    return violations


def _ffa_simple(settings: dict, n: int, specs) -> list[str]:
    if len(specs) != 1:
        return [f'{len(specs)} matches, expected one with all participants']
    return _once_each(n, specs, 'the match')


def _ffa_heats(settings: dict, n: int, specs) -> list[str]:
    players = int(settings.get('max_players_per_match', 8))
    first = [spec for spec in specs if _is_first_round(spec)]
    violations = _once_each(n, first, 'first round')
    sizes = sorted(len(seeds(spec)) for spec in first)
    if len(first) != math.ceil(n / players):
        violations.append(
            f'{len(first)} heats in the first round, expected '
            f'{math.ceil(n / players)}'
        )
    if sizes and (sizes[-1] > players or sizes[-1] - sizes[0] > 1):
        violations.append(
            f'heat sizes {sorted(set(sizes))} for at most {players}'
        )
    last = max(spec.round_no for spec in specs)
    if sum(1 for spec in specs if spec.round_no == last) != 1:
        violations.append('the last round is not a single match')
    return violations


_CHECKS = {
    StageType.single_elimination: _single_elimination,
    StageType.double_elimination: _double_elimination,
    StageType.round_robin_groups: _groups,
    StageType.league: _league,
    StageType.swiss: _swiss,
    StageType.ffa_simple: _ffa_simple,
    StageType.ffa_single_elimination: _ffa_heats,
    StageType.ffa_flatout2_single_elimination: _ffa_heats,
}
