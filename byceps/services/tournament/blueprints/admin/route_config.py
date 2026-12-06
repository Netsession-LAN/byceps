"""
byceps.services.tournament.blueprints.admin.route_config
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations


CREATE_WIZARD_SESSION_KEY = 'tournament_create_wizard'
STAGE_BUILDER_WIZARD_SESSION_KEY = 'tournament_stage_builder_wizard'
TOURNAMENT_DETAIL_TABS = {
    'overview',
    'stages',
    'participants',
    'matches',
    'prizes',
}
