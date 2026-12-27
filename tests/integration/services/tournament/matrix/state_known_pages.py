"""
Known deviations of the code from the state table "pages × situation",
by finding.

The pages name no error key, so there are no error texts.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .state_known import ErrorTexts, KnownStateDeviation


ERROR_TEXTS: ErrorTexts = {}


KNOWN_PAGE_DEVIATIONS: list[KnownStateDeviation] = []
