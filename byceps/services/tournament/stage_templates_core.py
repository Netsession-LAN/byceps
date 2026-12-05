"""
byceps.services.tournament.stage_templates_core
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The stage templates of the core: knockout, double knockout, groups or
Swiss before a knockout, league and Swiss alone, and the free-for-all
formats.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import gettext

from .forms.stage_template import (
    FFA_PLAYERS_PER_MATCH_CHOICES,
    FLATOUT2_PLAYERS_PER_MATCH_CHOICES,
    grand_final_field,
    group_count_field,
    main_stage_size_field,
    main_stage_type_field,
    placement_points_field,
    players_per_match_field,
    swiss_threshold_field,
    use_preliminary_field,
)
from .models import StageType, TournamentMode
from .stage_template_apply import (
    apply_ffa_points,
    apply_league,
    apply_swiss,
    build_with_stage_builder,
    default_size_values,
    get_grand_final,
    get_int,
    get_main_stage_type,
)
from .stage_template_models import StageTemplate


_FFA_ELIMINATION = StageType.ffa_single_elimination
_FLATOUT2 = StageType.ffa_flatout2_single_elimination


def _ffa_fields() -> dict:
    return {
        'main_stage_size': main_stage_size_field(),
        'max_players_per_match': players_per_match_field(
            FFA_PLAYERS_PER_MATCH_CHOICES
        ),
    }


SINGLE_ELIMINATION = StageTemplate(
    key='single_elimination',
    mode=TournamentMode.duel,
    label=lambda: gettext('Knockout'),
    description=lambda: gettext(
        'One knockout bracket; whoever loses a match is out.'
    ),
    make_fields=lambda: {'main_stage_size': main_stage_size_field()},
    apply=lambda request: build_with_stage_builder(
        request, main_stage_type=StageType.single_elimination
    ),
    default_values=default_size_values,
    is_default=True,
)

DOUBLE_ELIMINATION = StageTemplate(
    key='double_elimination',
    mode=TournamentMode.duel,
    label=lambda: gettext('Double knockout'),
    description=lambda: gettext(
        'Knockout bracket with a second chance in the loser bracket.'
    ),
    make_fields=lambda: {
        'main_stage_size': main_stage_size_field(),
        'grand_final': grand_final_field(),
    },
    apply=lambda request: build_with_stage_builder(
        request,
        main_stage_type=StageType.double_elimination,
        grand_final=get_grand_final(request.values),
    ),
    default_values=default_size_values,
)

GROUPS_AND_KNOCKOUT = StageTemplate(
    key='groups_and_knockout',
    mode=TournamentMode.duel,
    label=lambda: gettext('Groups + knockout'),
    description=lambda: gettext(
        'Round robin groups first; the best of each group advance to the '
        'main stage.'
    ),
    make_fields=lambda: {
        'main_stage_size': main_stage_size_field(),
        'main_stage_type': main_stage_type_field(),
        'grand_final': grand_final_field(),
        'round_robin_group_count': group_count_field(),
    },
    apply=lambda request: build_with_stage_builder(
        request,
        main_stage_type=get_main_stage_type(request.values),
        grand_final=get_grand_final(request.values),
        preliminary_type=StageType.round_robin_groups,
        round_robin_builder_mode=(
            'manual_group_count'
            if request.values.get('round_robin_group_count')
            else 'standard'
        ),
        round_robin_group_count=request.values.get('round_robin_group_count'),
    ),
    advanced_fields=frozenset({'round_robin_group_count'}),
    default_values=default_size_values,
)

SWISS_AND_KNOCKOUT = StageTemplate(
    key='swiss_and_knockout',
    mode=TournamentMode.duel,
    label=lambda: gettext('Swiss + knockout'),
    description=lambda: gettext(
        'Swiss rounds first; the best advance to the main stage.'
    ),
    make_fields=lambda: {
        'main_stage_size': main_stage_size_field(),
        'main_stage_type': main_stage_type_field(),
        'grand_final': grand_final_field(),
        'swiss_threshold': swiss_threshold_field(),
    },
    apply=lambda request: build_with_stage_builder(
        request,
        main_stage_type=get_main_stage_type(request.values),
        grand_final=get_grand_final(request.values),
        preliminary_type=StageType.swiss,
        round_robin_builder_mode='standard',
        swiss_threshold=get_int(request.values, 'swiss_threshold', 3),
    ),
    advanced_fields=frozenset({'swiss_threshold'}),
    default_values=default_size_values,
)

LEAGUE = StageTemplate(
    key='league',
    mode=TournamentMode.duel,
    label=lambda: gettext('League'),
    description=lambda: gettext('Everyone plays everyone; the table decides.'),
    make_fields=dict,
    apply=apply_league,
)

SWISS = StageTemplate(
    key='swiss',
    mode=TournamentMode.duel,
    label=lambda: gettext('Swiss'),
    description=lambda: gettext('Swiss rounds only; the table decides.'),
    make_fields=lambda: {'swiss_threshold': swiss_threshold_field()},
    apply=apply_swiss,
    advanced_fields=frozenset({'swiss_threshold'}),
)

FFA_POINTS = StageTemplate(
    key='ffa_points',
    mode=TournamentMode.ffa,
    label=lambda: gettext('FFA: points rounds'),
    description=lambda: gettext(
        'All participants in one match; points by placement.'
    ),
    make_fields=lambda: {'placement_points': placement_points_field()},
    apply=apply_ffa_points,
)

FFA_KNOCKOUT = StageTemplate(
    key='ffa_knockout',
    mode=TournamentMode.ffa,
    label=lambda: gettext('FFA: knockout'),
    description=lambda: gettext(
        'Matches with several participants; the best of each match advance.'
    ),
    make_fields=_ffa_fields,
    apply=lambda request: build_with_stage_builder(
        request,
        main_stage_type=_FFA_ELIMINATION,
        max_players_per_match=get_int(
            request.values, 'max_players_per_match', 8
        ),
    ),
    default_values=default_size_values,
    is_default=True,
)

FFA_PRELIMINARY_AND_FINAL = StageTemplate(
    key='ffa_preliminary_and_final',
    mode=TournamentMode.ffa,
    label=lambda: gettext('FFA: preliminary round + final'),
    description=lambda: gettext(
        'An FFA knockout preliminary round if more participants register '
        'than fit into the main stage.'
    ),
    make_fields=_ffa_fields,
    apply=lambda request: build_with_stage_builder(
        request,
        main_stage_type=_FFA_ELIMINATION,
        max_players_per_match=get_int(
            request.values, 'max_players_per_match', 8
        ),
        preliminary_type=_FFA_ELIMINATION,
    ),
    default_values=default_size_values,
)

FLATOUT2 = StageTemplate(
    key='flatout2',
    mode=TournamentMode.ffa,
    label=lambda: gettext('FlatOut 2'),
    description=lambda: gettext(
        'FlatOut 2 races, with preliminary rounds if needed.'
    ),
    make_fields=lambda: {
        'main_stage_size': main_stage_size_field(),
        'max_players_per_match': players_per_match_field(
            FLATOUT2_PLAYERS_PER_MATCH_CHOICES
        ),
        'use_preliminary': use_preliminary_field(),
    },
    apply=lambda request: build_with_stage_builder(
        request,
        main_stage_type=_FLATOUT2,
        max_players_per_match=get_int(
            request.values, 'max_players_per_match', 8
        ),
        preliminary_type=(
            _FLATOUT2 if request.values.get('use_preliminary', True) else None
        ),
    ),
    advanced_fields=frozenset({'use_preliminary'}),
    default_values=default_size_values,
)


CORE_STAGE_TEMPLATES = (
    SINGLE_ELIMINATION,
    DOUBLE_ELIMINATION,
    GROUPS_AND_KNOCKOUT,
    SWISS_AND_KNOCKOUT,
    LEAGUE,
    SWISS,
    FFA_KNOCKOUT,
    FFA_PRELIMINARY_AND_FINAL,
    FLATOUT2,
    FFA_POINTS,
)
