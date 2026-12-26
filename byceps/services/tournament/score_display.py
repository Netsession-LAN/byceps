"""
byceps.services.tournament.score_display
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The text that shows the score of a result.

A result stores its text in the language-neutral form (e.g. `Recorded`
for FFA and FlatOut 2 results, which have no single score). It is
translated only when it is shown, in the language of the viewer.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from flask_babel import lazy_gettext


RECORDED_SCORE_DISPLAY = 'Recorded'


_LABELS_BY_STORED_DISPLAY = {
    RECORDED_SCORE_DISPLAY: lazy_gettext('Recorded'),
}


def get_score_display(score: Any) -> str | None:
    """Return the text of the score, translated if it is a stored
    marker, or `None` if there is none."""
    if not isinstance(score, dict):
        return None

    display = score.get('display')
    if not isinstance(display, str) or not display.strip():
        return None

    display = display.strip()
    label = _LABELS_BY_STORED_DISPLAY.get(display)
    return str(label) if label is not None else display
