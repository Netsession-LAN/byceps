"""
byceps.services.tournament.blueprints.site.routes_index
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tournament index, open matches and timetable.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import abort, g, request

from byceps.services.tournament.blueprints.extension_points import (
    collect_site_index_context,
)
from byceps.services.tournament.filter_parsing import (
    parse_tournament_mode,
    parse_tournament_status,
)
from byceps.services.tournament.match_queries import (
    get_open_matches_for_party,
)
from byceps.services.tournament.participant_admin_service import (
    get_active_participant_counts_for_tournaments,
)
from byceps.services.tournament.tournament_category_service import (
    get_tournament_categories_for_party,
)
from byceps.services.tournament.tournament_service import (
    get_tournaments_for_party,
)
from byceps.util.framework.templating import templated

from .blueprint import blueprint
from .common import (
    find_tournament_subnav_menu_id,
    get_categories_with_tournaments,
    get_main_nav_current_page_id,
)
from .open_match_rows import build_open_match_rows, load_open_match_data
from .routes_index_helpers import (
    build_index_filter_values,
    build_public_statuses_by_tournament_id,
    build_registration_states_by_tournament_id,
)
from .timetable_helpers import build_party_timetable
from .user_state_helpers import (
    get_party_coin_settings,
    get_user_registered_tournament_ids,
)


@blueprint.get('')
@blueprint.get('/')
@templated
def index():
    """List tournaments for this party."""
    if not g.party:
        abort(404)

    status_param = request.args.get('status')
    mode_param = request.args.get('mode')
    game = request.args.get('game')

    status = parse_tournament_status(status_param)
    mode = parse_tournament_mode(mode_param)

    tournaments = get_tournaments_for_party(
        g.party.id,
        status=status,
        mode=mode,
        game=game,
        visible_on_site=True,
    )
    categories = get_tournament_categories_for_party(g.party.id)
    categories_with_tournaments, uncategorized_tournaments = (
        get_categories_with_tournaments(categories, tournaments)
    )

    tournament_ids = {tournament.id for tournament in tournaments}
    registration_states_by_tournament_id = _build_registration_states(
        tournaments, tournament_ids
    )
    public_statuses_by_tournament_id = build_public_statuses_by_tournament_id(
        tournaments
    )
    coin_settings = get_party_coin_settings()
    current_page_id = get_main_nav_current_page_id()

    return {
        'tournaments': tournaments,
        'categories_with_tournaments': categories_with_tournaments,
        'uncategorized_tournaments': uncategorized_tournaments,
        'registration_states_by_tournament_id': registration_states_by_tournament_id,
        'public_statuses_by_tournament_id': public_statuses_by_tournament_id,
        **build_index_filter_values(status_param, mode_param, game),
        'coin_settings': coin_settings,
        'current_page': current_page_id,
        'current_global_subnav_page': 'tournament_index',
        'subnav_menu_id': find_tournament_subnav_menu_id('tournament'),
        **collect_site_index_context(g.party.id, tournament_ids),
    }


def _build_registration_states(tournaments, tournament_ids) -> dict:
    active_participant_counts = get_active_participant_counts_for_tournaments(
        g.party.id, tournament_ids
    )
    user_registered_tournament_ids = get_user_registered_tournament_ids(
        g.party.id, tournament_ids
    )
    return build_registration_states_by_tournament_id(
        tournaments,
        active_participant_counts,
        user_registered_tournament_ids,
    )


@blueprint.get('/open-matches')
@templated
def open_matches():
    """Show open matches."""
    if not g.party:
        abort(404)

    matches = get_open_matches_for_party(g.party.id)
    rows = build_open_match_rows(
        matches, load_open_match_data(g.party.id, matches)
    )

    current_page_id = get_main_nav_current_page_id()

    return {
        'rows': rows,
        'current_page': current_page_id,
        'current_global_subnav_page': 'tournament_open_matches',
        'subnav_menu_id': find_tournament_subnav_menu_id(
            'tournament_open_matches',
            'tournament',
        ),
    }


@blueprint.get('/timetable')
@templated
def timetable():
    """Show a cross-tournament timetable for this party."""
    if not g.party:
        abort(404)

    current_page_id = get_main_nav_current_page_id()
    selected_day_iso = (request.args.get('day') or '').strip() or None

    return {
        'timetable': build_party_timetable(
            g.party, selected_day_iso=selected_day_iso
        ),
        'current_page': current_page_id,
        'current_global_subnav_page': 'tournament_timetable',
        'subnav_menu_id': find_tournament_subnav_menu_id(
            'tournament_timetable',
            'tournament',
        ),
    }
