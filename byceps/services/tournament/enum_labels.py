"""
byceps.services.tournament.enum_labels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Translatable labels for the tournament system's enum values, so pages
show "Draft" instead of "draft". Used as template filter `tournament_label`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from enum import Enum

from flask_babel import lazy_gettext

from .models import (
    CheckinState,
    CoinChargeMode,
    CoinLedgerEntryKind,
    CoinRefundPolicy,
    MatchState,
    ParticipantStatus,
    ParticipantType,
    RegistrationMode,
    StageStatus,
    StageType,
    TeamMemberRole,
    TournamentMode,
    TournamentStatus,
)
from .stage_grand_final import has_double_grand_final


_LABELS = {
    TournamentStatus.draft: lazy_gettext('Draft'),
    TournamentStatus.live: lazy_gettext('Running'),
    TournamentStatus.canceled: lazy_gettext('Canceled'),
    TournamentStatus.closed: lazy_gettext('Completed'),
    StageStatus.draft: lazy_gettext('Draft'),
    StageStatus.live: lazy_gettext('Running'),
    StageStatus.closed: lazy_gettext('Completed'),
    TournamentMode.duel: lazy_gettext('Duel'),
    TournamentMode.ffa: lazy_gettext('Free for all (FFA)'),
    RegistrationMode.solo: lazy_gettext('Solo'),
    RegistrationMode.team: lazy_gettext('Teams'),
    ParticipantType.user: lazy_gettext('Player'),
    ParticipantType.team: lazy_gettext('Team'),
    ParticipantStatus.forming: lazy_gettext('Forming'),
    ParticipantStatus.ready: lazy_gettext('Ready'),
    ParticipantStatus.locked: lazy_gettext('Locked'),
    ParticipantStatus.dropped: lazy_gettext('Withdrawn'),
    CheckinState.pending: lazy_gettext('Pending'),
    CheckinState.checked_in: lazy_gettext('Checked in'),
    CheckinState.missed: lazy_gettext('Missed'),
    TeamMemberRole.captain: lazy_gettext('Captain'),
    TeamMemberRole.player: lazy_gettext('Player'),
    TeamMemberRole.substitute: lazy_gettext('Substitute'),
    MatchState.pending: lazy_gettext('Waiting for opponent'),
    MatchState.ready: lazy_gettext('Ready to play'),
    MatchState.pending_confirmation: lazy_gettext('Awaiting confirmation'),
    MatchState.needs_admin_review: lazy_gettext('Admin review'),
    MatchState.completed: lazy_gettext('Completed'),
    MatchState.disputed: lazy_gettext('Disputed'),
    CoinLedgerEntryKind.tournament_registration_charge: lazy_gettext(
        'Tournament registration'
    ),
    CoinLedgerEntryKind.tournament_registration_refund: lazy_gettext(
        'Tournament registration refund'
    ),
    CoinLedgerEntryKind.admin_adjustment: lazy_gettext('Adjustment (admin)'),
    CoinChargeMode.captain_only: lazy_gettext('Only the captain pays'),
    CoinChargeMode.all_members: lazy_gettext('Every member pays'),
    CoinRefundPolicy.until_start: lazy_gettext(
        'Refund until the tournament starts'
    ),
    CoinRefundPolicy.until_first_match: lazy_gettext(
        'Refund until the first own match'
    ),
}


RESULT_REPORT_MODE_LABELS = {
    'admin_only': lazy_gettext('Only admins enter results'),
    'both_must_confirm': lazy_gettext(
        'Both teams must confirm the same result'
    ),
    'winner_can_report': lazy_gettext('Winner may report the result'),
    'loser_can_report': lazy_gettext('Loser may report the result'),
}


def report_mode_label(value: str | None) -> str:
    """Label of a stage's `result_report_mode` setting (template filter
    `tournament_report_mode`)."""
    label = RESULT_REPORT_MODE_LABELS.get(value or 'both_must_confirm')
    return str(label) if label is not None else str(value)


_STAGE_TYPE_NAMES = {
    StageType.single_elimination: lazy_gettext('Single Elimination'),
    StageType.double_elimination: lazy_gettext('Double Elimination'),
    StageType.round_robin_groups: lazy_gettext('Round Robin Groups'),
    StageType.league: lazy_gettext('League'),
    StageType.swiss: lazy_gettext('Swiss'),
    StageType.ffa_simple: lazy_gettext('FFA Simple'),
    StageType.ffa_single_elimination: lazy_gettext('FFA Single Elimination'),
    StageType.ffa_flatout2_single_elimination: lazy_gettext('FlatOut 2'),
}


def stage_type_display_name(stage_type: StageType | None) -> str:
    """Translated name of a stage type, e.g. "Double Elimination"."""
    if stage_type is None:
        return '-'
    return str(_STAGE_TYPE_NAMES[stage_type])


def stage_display_name(stage) -> str:
    """Translated name of the type of a stage, its grand final option
    included (template filter `tournament_stage_type`)."""
    if has_double_grand_final(stage):
        return str(lazy_gettext('Double Elimination + Double Grand Final'))
    return stage_type_display_name(stage.type if stage else None)


def lazy_enum_label(value: Enum):
    """The label as lazy string, usable in form choices at import time."""
    return _LABELS.get(value, value.value)


def enum_label(value: Enum | None) -> str:
    """Return the translated label, or the raw value for unknown ones."""
    if value is None:
        return ''

    label = _LABELS.get(value)
    if label is None:
        return str(getattr(value, 'value', value))

    return str(label)


def match_state_label(state: MatchState, slots) -> str:
    """Return the label of a match state; a waiting match waits for its
    opponent only when exactly one participant is set, otherwise for the
    participants (template global `tournament_match_state_label`)."""
    if state == MatchState.pending:
        known_count = sum(1 for slot in slots or () if _has_participant(slot))
        if known_count != 1:
            return str(lazy_gettext('Waiting for participants'))
    return enum_label(state)


def _has_participant(slot) -> bool:
    """A match slot, or a slot of the bracket display (a dict)."""
    if isinstance(slot, dict):
        return slot.get('participant') is not None
    return slot.participant_id is not None
