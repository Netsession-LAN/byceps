"""
Which settings (columns of the tournament table, keys of the stage and
match settings) the matrix varies, and with which values. The
completeness proof N9 compares this table with the inventory: every
setting has to be a dimension, with at least two values.

Values are written as the matrix sets them; `'(planner)'` means the
stage builder writes the key from the dimension named.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.models import (
    CoinChargeMode,
    CoinRefundPolicy,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.result_report_mode import RESULT_REPORT_MODES

from .cases import CHECKIN_ALL, CHECKIN_OFF, ENTRIES
from .crossing_t1 import MOMENTS, SUBSTITUTES, TEAM_SIZES
from .crossing_t1_driver import FULL_LIMIT
from .crossing_t2a import ROUNDS, SIZES
from .expectations import (
    HAND_TOP_N,
    HAND_TOP_N_PER_GROUP,
    HAND_TOP_N_PER_MATCH,
    PARTICIPANT_LIMIT,
    PARTICIPANT_LIMITS,
)
from .formats import (
    FFA_MAX_PLAYERS,
    FLATOUT2_MAX_PLAYERS,
    PER_GROUP,
    PER_STAGE,
    SWISS_THRESHOLD,
)


PLANNER = '(planner)'


def _values(*values) -> tuple[str, ...]:
    return tuple(str(v.value if hasattr(v, 'value') else v) for v in values)


DIMENSIONS: dict[str, tuple[str, ...]] = {
    # tournament table
    'mode': _values(*TournamentMode),
    'registration_mode': _values(*sorted({e.mode.value for e in ENTRIES})),
    # crossing (T1) crosses every team size and number of substitutes
    'team_size': _values(
        *sorted({e.team_size for e in ENTRIES} | set(TEAM_SIZES))
    ),
    'substitute_count': _values(
        *sorted({e.substitutes for e in ENTRIES} | set(SUBSTITUTES))
    ),
    'checkin_open_at': (CHECKIN_OFF, CHECKIN_ALL),
    'checkin_close_at': (CHECKIN_OFF, CHECKIN_ALL),
    # crossing: T1 a full tournament, T2b/T4 the limit fitting the field
    'participant_limit': _values(
        *sorted({PARTICIPANT_LIMIT, FULL_LIMIT, *PARTICIPANT_LIMITS})
    ),
    # crossing (T1): registering and joining against both moments
    'registration_deadline': ('none', *MOMENTS),
    'roster_lock_at': ('none', *MOMENTS),
    'coin_cost': _values(0, 3),
    'coin_charge_mode': _values(*CoinChargeMode),
    'coin_refund_policy': _values(*CoinRefundPolicy),
    'status': ('draft', 'live', 'closed', 'canceled'),
    # stage settings
    'result_report_mode': _values(*sorted(RESULT_REPORT_MODES)),
    'include_consolation_final': _values(True, False),
    # crossing (T2a): every value the form allows
    'swiss_threshold': _values(*sorted({SWISS_THRESHOLD, 2, 3, 4})),
    'max_players_per_match': _values(
        *sorted({FFA_MAX_PLAYERS, FLATOUT2_MAX_PLAYERS, *SIZES})
    ),
    'group_size': _values(*SIZES),
    'participant_source_mode': (
        'tournament',
        'stage_qualifiers',
        'stage_match_qualifiers',
        'builder_fixed_participants',
    ),
    'qualifier_selection_mode': (PER_STAGE, PER_GROUP),
    'qualifier_source_stage_ids': ('one source', 'two sources'),
    'qualifier_top_n': _values(HAND_TOP_N, HAND_TOP_N_PER_GROUP),
    'qualifier_top_n_per_match': _values(HAND_TOP_N_PER_MATCH),
    'match_duration_minutes': _values(20),
    'break_between_rounds_minutes': _values(5),
    'flatout2_manual_stage': _values(True, False),
    'flatout2_rounds': (PLANNER,),
    'flatout2_round_hosts': (PLANNER,),
    'flatout2_match_blueprints': ('by hand',),
    'flatout2_races': ('one race',),
    'host_participant_id': ('first of the match',),
    'round_count': (PLANNER, *_values(*ROUNDS)),
    'builder_kind': (PLANNER,),
    'builder_role': ('main', 'preliminary'),
    'builder_main_stage_size': _values(8),
    'builder_generation_basis': ('ready',),
    'builder_preliminary_stage_id': (PLANNER,),
    'builder_round_robin_mode': ('standard',),
}

# The stage types the matrix covers, for the record.
STAGE_TYPES = _values(*StageType)
