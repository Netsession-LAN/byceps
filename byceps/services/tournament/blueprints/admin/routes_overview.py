"""
byceps.services.tournament.blueprints.admin.routes_overview
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from byceps.services.tournament.blueprints.admin.routes_overview_coins import (
    register_coin_routes,
)
from byceps.services.tournament.blueprints.admin.routes_overview_index import (
    register_category_create_routes,
    register_category_update_routes,
    register_overview_routes,
)
from byceps.services.tournament.blueprints.admin.routes_overview_prizes import (
    register_tournament_prize_create_routes,
    register_tournament_prize_delete_routes,
    register_tournament_prize_update_routes,
)
from byceps.services.tournament.blueprints.admin.routes_overview_rule_templates import (
    register_rule_template_create_routes,
    register_rule_template_update_routes,
)
from byceps.services.tournament.blueprints.admin.routes_overview_sponsor_logos import (
    register_sponsor_logo_edit_routes,
    register_sponsor_logo_upload_routes,
)
from byceps.services.tournament.blueprints.admin.routes_overview_tournament_logos import (
    register_tournament_logo_edit_routes,
    register_tournament_logo_upload_routes,
)


def register(blueprint):
    register_overview_routes(blueprint)
    register_coin_routes(blueprint)
    register_tournament_logo_upload_routes(blueprint)
    register_tournament_logo_edit_routes(blueprint)
    register_sponsor_logo_upload_routes(blueprint)
    register_sponsor_logo_edit_routes(blueprint)
    register_category_create_routes(blueprint)
    register_category_update_routes(blueprint)
    register_rule_template_create_routes(blueprint)
    register_rule_template_update_routes(blueprint)
    register_tournament_prize_create_routes(blueprint)
    register_tournament_prize_update_routes(blueprint)
    register_tournament_prize_delete_routes(blueprint)
