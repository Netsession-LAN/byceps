"""
Known deviations of the registration and the start from the user
guide in the subspace T1 of the crossing, by finding.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from .crossing_known import KnownCrossDeviation


# Joining an existing team on the site after the registration deadline,
# but before the roster lock, is allowed now, as the guide says
# (organizing.rst "Roster lock"); no deviation is known.
KNOWN_T1_DEVIATIONS: list[KnownCrossDeviation] = []
