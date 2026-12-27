"""
The structural combinations ("format cores") of the matrix: tournament
mode, how the stages are set up, main stage type, preliminary type and
where the participants of a following stage come from.

Validity is not maintained by hand: it is asked from the checks of the
tournament service (stage builder validation, stage type registry,
stage form choices).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from byceps.services.tournament.engines.registry import (
    get_stage_type_spec,
    get_stage_type_specs,
)
from byceps.services.tournament.ffa_stage_builder_validation import (
    validate_ffa_stage_builder_settings,
)
from byceps.services.tournament.models import (
    GrandFinal,
    RegistrationMode,
    StageBuilderStructure,
    StageFamily,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.registration_validation import (
    is_stage_type_compatible_with_registration_mode,
)
from byceps.services.tournament.stage_builder_parts import (
    StageTiming,
    validate_duel_builder_input,
)
from byceps.services.tournament.stage_builder_settings import (
    STAGE_BUILDER_MAIN_STAGE_SIZES,
)
from byceps.services.tournament.stage_form_choices import (
    build_stage_form_type_choices,
)
from byceps.services.tournament.stage_grand_final import (
    GRAND_FINAL_SETTING_KEY,
)
from byceps.services.tournament.stage_pairs import (
    CORE_PAIRS,
    get_main_stage_types,
    get_stage_pairs,
)


# Setups
PLANNER = 'plan'
SINGLE = 'hand1'
PRELIM_MAIN = 'hand2'
MULTI_SOURCE = 'multi'

# Where the participants of the (last) stage come from
FIELD = 'field'
PER_STAGE = 'per_stage'
PER_GROUP = 'per_group'
PER_MATCH = 'per_match'
BUILDER = 'builder'

MAIN_STAGE_SIZE = min(STAGE_BUILDER_MAIN_STAGE_SIZES)
FFA_MAX_PLAYERS = 4
FLATOUT2_MAX_PLAYERS = 8
SWISS_THRESHOLD = 3

NO_TIMING = StageTiming(
    match_duration_minutes=None,
    max_matches_per_round=None,
    break_between_rounds_minutes=None,
)

_SHORT_NAMES = {
    StageType.single_elimination: 'se',
    StageType.double_elimination: 'de',
    StageType.round_robin_groups: 'groups',
    StageType.league: 'league',
    StageType.swiss: 'swiss',
    StageType.ffa_simple: 'ffasimple',
    StageType.ffa_single_elimination: 'ffase',
    StageType.ffa_flatout2_single_elimination: 'fo2',
}


# Double elimination with a double grand final is one type with an
# option; the matrix keeps both as variants, under
# their former short names.
DOUBLE_GRAND_FINAL_NAME = 'dgf'


def short_name(
    stage_type: StageType | None,
    grand_final: GrandFinal = GrandFinal.single,
) -> str:
    if stage_type is None:
        return 'none'
    if (
        stage_type == StageType.double_elimination
        and grand_final == GrandFinal.double
    ):
        return DOUBLE_GRAND_FINAL_NAME
    return _SHORT_NAMES[stage_type]


def type_variants(
    stage_types,
) -> list[tuple[StageType, GrandFinal]]:
    """Each stage type with its grand final options: double
    elimination twice (single and double grand final)."""
    return [
        (stage_type, grand_final)
        for stage_type in stage_types
        for grand_final in (
            (GrandFinal.single, GrandFinal.double)
            if stage_type == StageType.double_elimination
            else (GrandFinal.single,)
        )
    ]


def grand_final_settings(
    stage_type: StageType | None, grand_final: GrandFinal
) -> dict[str, str]:
    """The setting the stage form writes for a double elimination
    stage (none for other types)."""
    if stage_type != StageType.double_elimination:
        return {}
    return {GRAND_FINAL_SETTING_KEY: grand_final.value}


@dataclass(frozen=True, kw_only=True)
class Core:
    """A format core: everything that decides the structure."""

    mode: TournamentMode
    setup: str
    main: StageType
    prelim: StageType | None = None
    source: str = FIELD
    second_prelim: StageType | None = None
    # The grand final of a double elimination main stage/preliminary.
    grand_final: GrandFinal = GrandFinal.single
    prelim_grand_final: GrandFinal = GrandFinal.single
    # The admin UI offers the combination (otherwise: service only).
    form_reachable: bool = True

    @property
    def id(self) -> str:
        parts = [self.mode.value, self.setup]
        if self.second_prelim is not None:
            parts.append(short_name(self.second_prelim))
        if self.prelim is not None:
            parts.append(short_name(self.prelim, self.prelim_grand_final))
        if self.source not in {FIELD, BUILDER}:
            parts.append(self.source.replace('_', ''))
        parts.append(short_name(self.main, self.grand_final))
        return '-'.join(parts)

    @property
    def stage_types(self) -> set[StageType]:
        types = {self.main, self.prelim, self.second_prelim}
        return {t for t in types if t is not None}

    @property
    def has_follow_up_stage(self) -> bool:
        return self.prelim is not None


@dataclass(frozen=True, kw_only=True)
class Verdict:
    core: Core
    valid: bool
    reason: str


# --- stage builder ---------------------------------------------------


def builder_verdicts() -> list[Verdict]:
    """Every mode × main stage type × preliminary type for the stage
    builder, judged by the builder's own validation."""
    verdicts = []
    for mode in TournamentMode:
        reachable = _builder_form_choices(mode)
        for main, grand_final in type_variants(StageType):
            for prelim in [None, *StageType]:
                core = Core(
                    mode=mode,
                    setup=PLANNER,
                    main=main,
                    prelim=prelim,
                    source=BUILDER,
                    grand_final=grand_final,
                    form_reachable=(main, prelim) in reachable,
                )
                error = builder_validation_error(core)
                verdicts.append(
                    Verdict(core=core, valid=error is None, reason=error or '')
                )
    return verdicts


def _max_players(core: Core, uses_flatout2: bool) -> int | None:
    if core.mode == TournamentMode.duel:
        return None
    return FLATOUT2_MAX_PLAYERS if uses_flatout2 else FFA_MAX_PLAYERS


def builder_structure(core: Core) -> StageBuilderStructure:
    """The stage builder input for a core, with the default options of
    the preliminary type."""
    prelim = core.prelim
    uses_flatout2 = StageType.ffa_flatout2_single_elimination in {
        core.main,
        prelim,
    }
    return StageBuilderStructure(
        main_stage_type=core.main,
        main_stage_size=MAIN_STAGE_SIZE,
        grand_final=core.grand_final,
        max_players_per_match=_max_players(core, uses_flatout2),
        preliminary_type=prelim,
        round_robin_builder_mode=(
            'standard' if prelim == StageType.round_robin_groups else None
        ),
        swiss_threshold=(
            SWISS_THRESHOLD if prelim == StageType.swiss else None
        ),
    )


def builder_validation_error(core: Core) -> str | None:
    structure = builder_structure(core)
    if core.mode == TournamentMode.duel:
        return validate_duel_builder_input(structure, NO_TIMING)
    result = validate_ffa_stage_builder_settings(structure)
    return result.unwrap_err() if result.is_err() else None


_SE = StageType.single_elimination
_DE = StageType.double_elimination
_FFA_SE = StageType.ffa_single_elimination
_FO2 = StageType.ffa_flatout2_single_elimination

# (main, preliminary) of the stage templates that build with the stage
# builder: knockout, double knockout, groups or Swiss + knockout; FFA
# knockout, FFA preliminary + final, FlatOut 2 with or without
# preliminary rounds.
_TEMPLATE_BUILDER_PAIRS = {
    TournamentMode.duel: frozenset(
        (main, prelim)
        for main in (_SE, _DE)
        for prelim in (None, StageType.round_robin_groups, StageType.swiss)
    ),
    TournamentMode.ffa: frozenset(
        {(_FFA_SE, None), (_FFA_SE, _FFA_SE), (_FO2, None), (_FO2, _FO2)}
    ),
}


def _builder_form_choices(
    mode: TournamentMode,
) -> frozenset[tuple[StageType, StageType | None]]:
    """The pairs the stage templates of the admin UI build with the
    stage builder."""
    return _TEMPLATE_BUILDER_PAIRS[mode]


# --- stages by hand --------------------------------------------------


def single_stage_verdicts() -> list[Verdict]:
    """Every mode × stage type as the only stage, judged by the stage
    type registry and the choices of the stage form."""
    verdicts = []
    for mode in TournamentMode:
        for stage_type, grand_final in type_variants(StageType):
            core = Core(
                mode=mode,
                setup=SINGLE,
                main=stage_type,
                grand_final=grand_final,
            )
            error = hand_stage_type_error(mode, stage_type)
            verdicts.append(
                Verdict(core=core, valid=error is None, reason=error or '')
            )
    return verdicts


def hand_stage_type_error(
    mode: TournamentMode, stage_type: StageType
) -> str | None:
    spec = get_stage_type_spec(stage_type)
    expected_family = (
        StageFamily.duel if mode == TournamentMode.duel else StageFamily.ffa
    )
    if spec.family != expected_family:
        return 'The stage type does not fit the tournament mode.'
    if not spec.enabled:
        return 'The stage type is disabled.'
    offered = {
        value
        for value, _ in build_stage_form_type_choices(
            mode, RegistrationMode.solo.value
        )
    }
    if stage_type.value not in offered:
        return 'The stage form does not offer the type.'
    for registration_mode in RegistrationMode:
        if not is_stage_type_compatible_with_registration_mode(
            stage_type, registration_mode
        ):
            return f'The stage type does not fit {registration_mode.value}.'
    return None


def _hand_types(mode: TournamentMode) -> list[StageType]:
    return [
        spec.type
        for spec in get_stage_type_specs()
        if hand_stage_type_error(mode, spec.type) is None
    ]


def _hand_main_types(
    mode: TournamentMode, prelim: StageType
) -> list[StageType]:
    """Main stage types: the knockout formats of the stage builder for
    duels (after groups also a league as final group), every format for
    FFA."""
    if mode == TournamentMode.ffa:
        return _hand_types(mode)
    mains = set(get_main_stage_types(StageFamily.duel))
    if prelim == StageType.round_robin_groups:
        mains.add(StageType.league)
    return [t for t in _hand_types(mode) if t in mains]


def _sources_for(prelim: StageType) -> list[str]:
    """Qualification modes that apply to a preliminary type: per group
    only for groups, per match only for FFA knockouts."""
    sources = [PER_STAGE]
    if prelim == StageType.round_robin_groups:
        sources.append(PER_GROUP)
    if prelim in {
        StageType.ffa_single_elimination,
        StageType.ffa_flatout2_single_elimination,
    }:
        sources.append(PER_MATCH)
    return sources


def prelim_main_cores() -> list[Core]:
    return [
        Core(
            mode=mode,
            setup=PRELIM_MAIN,
            main=main,
            prelim=prelim,
            source=source,
            # The stage form offers qualifiers per stage and per group.
            form_reachable=source != PER_MATCH,
            grand_final=grand_final,
            prelim_grand_final=prelim_grand_final,
        )
        for mode in TournamentMode
        for prelim, prelim_grand_final in type_variants(_hand_types(mode))
        for source in _sources_for(prelim)
        for main, grand_final in type_variants(_hand_main_types(mode, prelim))
    ]


def multi_source_cores() -> list[Core]:
    """Representatives: two preliminaries over the whole field feeding
    one main stage (the shape of a multi-day qualifier)."""
    duel, ffa = TournamentMode.duel, TournamentMode.ffa
    se = StageType.single_elimination
    return [
        Core(mode=duel, setup=MULTI_SOURCE, main=se, prelim=se,
                second_prelim=se, source=PER_STAGE),
        Core(mode=duel, setup=MULTI_SOURCE, main=se,
                prelim=StageType.round_robin_groups,
                second_prelim=StageType.round_robin_groups, source=PER_STAGE),
        Core(mode=duel, setup=MULTI_SOURCE,
                main=StageType.double_elimination, prelim=StageType.swiss,
                second_prelim=se, source=PER_STAGE),
        Core(mode=ffa, setup=MULTI_SOURCE,
                main=StageType.ffa_single_elimination,
                prelim=StageType.ffa_simple, second_prelim=StageType.ffa_simple,
                source=PER_STAGE),
    ]  # fmt: skip


# --- pairs by hand that stay allowed -----------------------------

# The target: by hand, only these pairs of preliminary → main stage may
# be created anew (`docs/features/tournament/formats.rst`, allowed
# pairs). Double elimination with a single or a double grand final
# count as one type. Several preliminaries of the same type feed the
# same targets. Written out here, not read from `stage_pairs`, so the
# test compares the service with the documented table.
BY_HAND_ALLOWED_PAIRS = frozenset(
    {
        (StageType.round_robin_groups, StageType.single_elimination),
        (StageType.round_robin_groups, StageType.double_elimination),
        (StageType.round_robin_groups, StageType.league),
        (StageType.swiss, StageType.single_elimination),
        (StageType.swiss, StageType.double_elimination),
        (StageType.ffa_single_elimination, StageType.ffa_single_elimination),
        (StageType.ffa_single_elimination, StageType.ffa_simple),
        (
            StageType.ffa_flatout2_single_elimination,
            StageType.ffa_flatout2_single_elimination,
        ),
    }
)

# Pairs no template uses: only "add a stage by hand" creates them.
BY_HAND_ONLY_PAIRS = frozenset(
    {
        (StageType.round_robin_groups, StageType.league),
        (StageType.ffa_single_elimination, StageType.ffa_simple),
    }
)


def extension_pairs() -> frozenset[tuple[StageType, StageType]]:
    """The pairs extensions add to the core's (on a branch with
    extensions; they test their pairs themselves)."""
    return frozenset(
        (pair.preliminary_type, pair.main_type)
        for family in StageFamily
        for pair in get_stage_pairs(family)
        if pair not in CORE_PAIRS and pair.preliminary_type is not None
    )


def is_by_hand_allowed(core: Core) -> bool:
    """Whether the stages of a core may still be created anew by hand
    (otherwise only existing tournaments have them)."""
    if core.setup not in {PRELIM_MAIN, MULTI_SOURCE}:
        return True
    prelims = {core.prelim, core.second_prelim} - {None}
    return (
        len(prelims) == 1 and (core.prelim, core.main) in BY_HAND_ALLOWED_PAIRS
    )


def can_start_by_rule(core: Core) -> bool:
    """Whether a tournament with the stages of a core may still be
    started: a group stage needs a following stage that takes its best
    (otherwise only tournaments started before the rule have it)."""
    return not (
        core.setup == SINGLE and core.main == StageType.round_robin_groups
    )


# --- all of them -----------------------------------------------------


@cache
def all_verdicts() -> tuple[Verdict, ...]:
    hand2 = [
        Verdict(core=core, valid=True, reason='')
        for core in prelim_main_cores() + multi_source_cores()
    ]
    return tuple(builder_verdicts() + single_stage_verdicts() + hand2)


def valid_cores() -> list[Core]:
    return [verdict.core for verdict in all_verdicts() if verdict.valid]


def invalid_verdicts() -> list[Verdict]:
    return [verdict for verdict in all_verdicts() if not verdict.valid]
