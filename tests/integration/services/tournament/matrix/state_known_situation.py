"""
Known deviations of the code from the table "tournament situation ×
action" (state tables), by finding; the error messages of its error keys
(`err:…`) are in `state_known_situation_terms.py`.

Where two reasons hold, the table names both and a message for either
is right (`state_known.error_keys`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .state_known import KnownStateDeviation
from .state_known_situation_terms import ERROR_TEXTS  # noqa: F401


# No deviation is known. New deviations go here, by finding, with
# `rule()` and `cells()` from `state_known_situation_terms.py`.
KNOWN_SITUATION_DEVIATIONS: list[KnownStateDeviation] = []
