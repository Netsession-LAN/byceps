"""
byceps.services.tournament.blueprints.site.stage_render_seeds
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The bracket of a stage shows the seeds the stage was drawn with, not
the seeds the participants have in the tournament now (see
`byceps.services.tournament.stage_seeds`).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import replace

from byceps.services.tournament.stage_seeds import find_drawn_seeds


def with_drawn_seeds(stage, participants_by_id: dict) -> dict:
    """Return the participants with the seeds of the stage, if it has
    remembered them."""
    drawn_seeds = find_drawn_seeds(stage)
    if drawn_seeds is None:
        return participants_by_id

    return {
        participant_id: replace(
            participant, seed=drawn_seeds.get(participant_id)
        )
        for participant_id, participant in participants_by_id.items()
    }
