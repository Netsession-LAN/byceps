"""
byceps.services.tournament.blueprints.site.blueprint
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The blueprint of the public tournament pages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament.blueprints.assets import (
    create_assets_blueprint,
)
from byceps.util.framework.blueprint import create_blueprint


blueprint = create_blueprint('tournament', __name__)
blueprint.register_blueprint(create_assets_blueprint())
