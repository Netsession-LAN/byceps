"""
Independent arithmetic for the invariants: what a format should produce
for a number of participants, written down from the format rules in
the user guide (`docs/features/tournament/formats.rst`), not taken
from the engines.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import math

from byceps.services.tournament.models import StageType

from .formats import (
    BUILDER,
    Core,
    MAIN_STAGE_SIZE,
    PLANNER,
)


GROUP_SIZE = 4  # default group size of a round robin groups stage
HAND_TOP_N = 4  # qualifiers per source stage (stages by hand)
HAND_TOP_N_PER_GROUP = 2
HAND_TOP_N_PER_MATCH = 2
PARTICIPANT_LIMIT = 16
# The limits the tournament form offers besides "none".
PARTICIPANT_LIMITS = (8, 16, 32, 64, 128, 256, 512, 1024)

KNOCKOUT_TYPES = {
    StageType.single_elimination,
    StageType.double_elimination,
}


def participant_limit_for(count: int, core: Core | None = None) -> int:
    """The limit a lifecycle sets: 16, or the smallest the form offers
    that lets every entrant register. A plan without a preliminary takes
    no limit above its main stage: there, the main
    stage size."""
    if core is not None and is_plan_without_preliminary(core):
        return min(
            limit for limit in PARTICIPANT_LIMITS if limit >= MAIN_STAGE_SIZE
        )
    if count <= PARTICIPANT_LIMIT:
        return PARTICIPANT_LIMIT
    return min(limit for limit in PARTICIPANT_LIMITS if limit >= count)


def is_plan_without_preliminary(core: Core) -> bool:
    """The planner refuses a plan without a preliminary whose
    participant limit is above the main stage: such a
    plan takes at most as many participants as the main stage."""
    return core.setup == PLANNER and core.prelim is None


def fits_plan(core: Core, count: int) -> bool:
    return not is_plan_without_preliminary(core) or count <= MAIN_STAGE_SIZE


def bracket_size(participant_count: int) -> int:
    return 1 << max(1, math.ceil(math.log2(max(2, participant_count))))


def balanced_sizes(participant_count: int, group_count: int) -> list[int]:
    base, extra = divmod(participant_count, group_count)
    return [base + (1 if index < extra else 0) for index in range(group_count)]


def round_robin_group_sizes(participant_count: int) -> list[int]:
    """Groups of at most `GROUP_SIZE`, sizes differ by one at most."""
    group_count = max(1, math.ceil(participant_count / GROUP_SIZE))
    return balanced_sizes(participant_count, group_count)


def pairings(size: int) -> int:
    return size * (size - 1) // 2


def ffa_knockout_heat_counts(
    participant_count: int, max_players: int
) -> list[int]:
    """Heats per round: the participants split into heats of at most
    `max_players`, then heats again until one heat is left."""
    heats = [math.ceil(participant_count / max_players)]
    while heats[-1] > 1:
        heats.append(math.ceil(heats[-1] / max_players))
    return heats


def expected_played_matches(
    stage_type: StageType,
    participant_count: int,
    *,
    consolation_final: bool = True,
    max_players: int = 4,
    double_grand_final: bool = False,
) -> set[int] | None:
    """Matches with at least two participants; `None` if the format has
    no fixed number (Swiss, FlatOut 2)."""
    n = participant_count
    if n < 2:
        return {0}
    if stage_type == StageType.single_elimination:
        return {n - 1 + (1 if consolation_final and n >= 4 else 0)}
    if stage_type == StageType.double_elimination:
        # A second grand final only if the double grand final is on.
        return {2 * n - 2, 2 * n - 1} if double_grand_final else {2 * n - 2}
    if stage_type == StageType.round_robin_groups:
        return {sum(pairings(k) for k in round_robin_group_sizes(n))}
    if stage_type == StageType.league:
        return {pairings(n)}
    if stage_type == StageType.ffa_simple:
        return {1}
    if stage_type == StageType.ffa_single_elimination:
        return {sum(ffa_knockout_heat_counts(n, max_players))}
    return None


def expected_bye_count(stage_type: StageType, participant_count: int) -> int:
    if stage_type not in KNOCKOUT_TYPES:
        return 0
    return bracket_size(participant_count) - participant_count


# --- stage builder ----------------------------------------------------


def smallest_group_preliminary_count(main_stage_size: int) -> int:
    """The smallest number of participants above the main stage size for
    which groups can be formed: a group count that divides the main
    stage size, and every group at least two larger than its number of
    qualifiers."""
    for count in range(main_stage_size + 1, 64 * main_stage_size):
        if is_group_preliminary_possible(count, main_stage_size):
            return count
    raise AssertionError('no group distribution')


def is_group_preliminary_possible(count: int, main_stage_size: int) -> bool:
    return any(
        main_stage_size % groups == 0
        and count // groups >= main_stage_size // groups + 2
        for groups in range(2, main_stage_size + 1)
    )


def builder_preliminary_needed(core: Core, participant_count: int) -> bool:
    return (
        core.setup == PLANNER
        and core.prelim is not None
        and participant_count > MAIN_STAGE_SIZE
    )


def builder_preliminary_impossible(core: Core, participant_count: int) -> bool:
    """Too few participants for the group preliminary they need (the rule
    stays): generation has to fail cleanly."""
    return (
        builder_preliminary_needed(core, participant_count)
        and core.prelim == StageType.round_robin_groups
        and not is_group_preliminary_possible(
            participant_count, MAIN_STAGE_SIZE
        )
    )


def participant_counts(core: Core) -> list[int]:
    """The boundary numbers of participants for a core: 2, 3, 2^n−1,
    2^n, 2^n+1, the limit; with a preliminary also the smallest number
    that needs it, and the one just below."""
    n = MAIN_STAGE_SIZE
    counts = [2, 3, n - 1, n, n + 1, PARTICIPANT_LIMIT]
    if core.source == BUILDER and core.prelim == StageType.round_robin_groups:
        smallest = smallest_group_preliminary_count(n)
        counts += [smallest - 1, smallest]
    return sorted(n for n in set(counts) if fits_plan(core, n))
