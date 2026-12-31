"""
byceps.services.tournament.blueprints.site.match_state_labels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Labels for match states, shown to players.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import current_app
from flask_babel import gettext

from byceps.services.tournament.enum_labels import (
    enum_label,
    match_state_label,
)
from byceps.services.tournament.models import MatchState, TournamentStatus


def _get_clarification_label() -> str:
    return gettext('Being clarified')


_BRACKET_LABEL_FACTORIES = {
    MatchState.pending: lambda: gettext('Open'),
    MatchState.ready: lambda: gettext('Ready'),
    MatchState.pending_confirmation: lambda: gettext('Confirmation'),
    MatchState.needs_admin_review: _get_clarification_label,
    MatchState.completed: lambda: gettext('Done'),
    MatchState.disputed: _get_clarification_label,
}


def bracket_label(state: MatchState) -> str | None:
    """Return a short label that fits on a bracket card."""
    label_factory = _BRACKET_LABEL_FACTORIES.get(state)
    if label_factory is None:
        return None
    return label_factory()


def open_label(state: MatchState) -> str:
    """Return the label for the list of open matches."""
    match state:
        case MatchState.ready:
            return gettext('Ready to play')
        case MatchState.pending_confirmation:
            return gettext('Awaiting confirmation')
        case MatchState.needs_admin_review | MatchState.disputed:
            return _get_clarification_label()
        case _:
            return bracket_label(state)


def public_state_label(state: MatchState) -> str:
    """Return the label of the state for lists on the site: the public
    does not see whether the admins review or settle a dispute."""
    if state in {MatchState.needs_admin_review, MatchState.disputed}:
        return _get_clarification_label()
    return enum_label(state)


def situation_label(match, tournament, slots) -> str:
    """Return the label of a match on its page: a waiting match says
    what it waits for."""
    if match.state != MatchState.pending:
        return open_label(match.state)
    if tournament.status == TournamentStatus.draft:
        return gettext('The tournament has not started yet')
    if tournament.status == TournamentStatus.canceled:
        return gettext('The tournament has been canceled')
    if slots and all(slot.participant_id for slot in slots):
        return gettext('Waiting for the participants')
    return match_state_label(match.state, slots)


def open_class_name(state: MatchState) -> str:
    return {
        MatchState.ready: 'is-ready',
        MatchState.pending_confirmation: 'is-pending-confirmation',
        MatchState.needs_admin_review: 'is-needs-review',
    }.get(state, '')


def register_filters(blueprint) -> None:
    blueprint.add_app_template_filter(bracket_label, 'tournament_match_state')
    blueprint.add_app_template_filter(open_label, 'tournament_match_state_long')
    blueprint.add_app_template_filter(
        open_class_name, 'tournament_match_state_class'
    )
    blueprint.add_app_template_filter(enum_label, 'tournament_label')
    blueprint.add_app_template_global(
        match_state_label, 'tournament_match_state_label'
    )
    blueprint.add_app_template_global(
        situation_label, 'tournament_match_situation_label'
    )
    blueprint.add_app_template_global(
        get_max_upload_megabytes, 'tournament_max_upload_megabytes'
    )


def get_max_upload_megabytes() -> int:
    """Return the maximum upload size of the app, in whole megabytes."""
    max_bytes = current_app.config.get('MAX_CONTENT_LENGTH') or 0
    return max_bytes // (1024 * 1024)
