"""
byceps.services.tournament.review_reasons
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Why a match waits for the tournament admins (admin review or dispute),
as shown to admins and participants.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask_babel import lazy_gettext


_LABELS = {
    'conflicting_reports': lazy_gettext('The reports contradict each other.'),
    'confirmation_timeout': lazy_gettext(
        'The opponent did not confirm the report in time.'
    ),
    'result_contested': lazy_gettext('The opponent has contested the result.'),
    'completed_result_contested': lazy_gettext(
        'A participant has contested the completed result.'
    ),
    'participant_dropped': lazy_gettext(
        'A participant has withdrawn from the tournament.'
    ),
    'participant_disqualified': lazy_gettext(
        'A participant has been disqualified.'
    ),
}


def get_review_reason_label(reason_code: str | None) -> str:
    """Return the text for the reason; a dispute an admin has opened
    with an own reason is a dispute."""
    if reason_code is None:
        return str(lazy_gettext('The tournament admins check the match.'))
    label = _LABELS.get(reason_code)
    if label is None:
        return str(lazy_gettext('An admin has opened a dispute.'))
    return str(label)
