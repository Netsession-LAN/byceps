"""
byceps.services.tournament.blueprints.site.blueprint
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The blueprint of the public tournament pages.
"""

from byceps.services.tournament.blueprints.assets import (
    create_assets_blueprint,
)
from byceps.util.framework.blueprint import create_blueprint


blueprint = create_blueprint('tournament', __name__)
blueprint.register_blueprint(create_assets_blueprint())
