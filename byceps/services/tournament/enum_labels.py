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


_LABELS = {
    TournamentStatus.draft: lazy_gettext('Draft'),
    TournamentStatus.live: lazy_gettext('Live'),
    TournamentStatus.canceled: lazy_gettext('Canceled'),
    TournamentStatus.closed: lazy_gettext('Completed'),
    StageStatus.draft: lazy_gettext('Draft'),
    StageStatus.live: lazy_gettext('Live'),
    StageStatus.closed: lazy_gettext('Completed'),
    TournamentMode.duel: lazy_gettext('Duel'),
    TournamentMode.ffa: lazy_gettext('Free for all (FFA)'),
    RegistrationMode.solo: lazy_gettext('Solo'),
    RegistrationMode.team_captain_managed: lazy_gettext(
        'Teams (managed by captain)'
    ),
    RegistrationMode.team_preformed_only: lazy_gettext('Pre-formed teams only'),
    RegistrationMode.mixed: lazy_gettext('Mixed'),
    ParticipantType.user: lazy_gettext('Player'),
    ParticipantType.team: lazy_gettext('Team'),
    ParticipantStatus.forming: lazy_gettext('Forming'),
    ParticipantStatus.ready: lazy_gettext('Ready'),
    ParticipantStatus.checked_in: lazy_gettext('Checked in'),
    ParticipantStatus.locked: lazy_gettext('Locked'),
    ParticipantStatus.dropped: lazy_gettext('Withdrawn'),
    ParticipantStatus.eliminated: lazy_gettext('Eliminated'),
    CheckinState.pending: lazy_gettext('Pending'),
    CheckinState.checked_in: lazy_gettext('Checked in'),
    CheckinState.missed: lazy_gettext('Missed'),
    TeamMemberRole.captain: lazy_gettext('Captain'),
    TeamMemberRole.player: lazy_gettext('Player'),
    TeamMemberRole.substitute: lazy_gettext('Substitute'),
    MatchState.pending: lazy_gettext('Waiting for opponent'),
    MatchState.ready: lazy_gettext('Ready to play'),
    MatchState.in_progress: lazy_gettext('In progress'),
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
    CoinRefundPolicy.until_tournament_end: lazy_gettext(
        'Refund until the end of the tournament'
    ),
    CoinRefundPolicy.until_end_of_round_1: lazy_gettext(
        'Refund up to and including round 1'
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


def stage_type_display_name(stage_type: StageType | None) -> str:
    """Readable name of a stage type, e.g. "Double Elimination"."""
    if stage_type is None:
        return '-'
    if stage_type == StageType.ffa_flatout2_single_elimination:
        return 'FlatOut 2'
    words = stage_type.value.split('_')
    return ' '.join(
        'FFA' if word == 'ffa' else word.capitalize() for word in words
    )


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
