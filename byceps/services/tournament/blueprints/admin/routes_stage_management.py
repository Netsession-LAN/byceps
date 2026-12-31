"""
byceps.services.tournament.blueprints.admin.routes_stage_management
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.blueprints.admin.routes_stage_actions import (
    register_stage_delete_routes,
    register_stage_participant_source_routes,
    register_stage_reset_routes,
)
from byceps.services.tournament.blueprints.admin.routes_stage_form import (
    register_stage_create_routes,
    register_stage_update_routes,
)
from byceps.services.tournament.blueprints.admin.routes_stage_generation import (
    register_stage_generation_routes,
)


def register(blueprint):
    register_stage_create_routes(blueprint)
    register_stage_generation_routes(blueprint)
    register_stage_update_routes(blueprint)
    register_stage_participant_source_routes(blueprint)
    register_stage_reset_routes(blueprint)
    register_stage_delete_routes(blueprint)
