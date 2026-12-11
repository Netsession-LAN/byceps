"""
byceps.services.tournament.blueprints.site.match_state_labels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Labels for match states, shown to players.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import current_app
from flask_babel import gettext

from byceps.services.tournament.enum_labels import enum_label
from byceps.services.tournament.models import MatchState


_BRACKET_LABEL_FACTORIES = {
    MatchState.pending: lambda: gettext('Open'),
    MatchState.ready: lambda: gettext('Ready'),
    MatchState.in_progress: lambda: gettext('Live'),
    MatchState.pending_confirmation: lambda: gettext('Confirmation'),
    MatchState.needs_admin_review: lambda: gettext('Review'),
    MatchState.completed: lambda: gettext('Done'),
    MatchState.disputed: lambda: gettext('Disputed'),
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
        case MatchState.needs_admin_review:
            return gettext('Admin review')
        case _:
            return bracket_label(state)


def open_class_name(state: MatchState) -> str:
    return {
        MatchState.ready: 'is-ready',
        MatchState.in_progress: 'is-live',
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
        get_max_upload_megabytes, 'tournament_max_upload_megabytes'
    )


def get_max_upload_megabytes() -> int:
    """Return the maximum upload size of the app, in whole megabytes."""
    max_bytes = current_app.config.get('MAX_CONTENT_LENGTH') or 0
    return max_bytes // (1024 * 1024)
