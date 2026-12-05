"""
byceps.services.tournament.blueprints.admin.public_ranking
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The address of a tournament's final standings on the website of its
party.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any

from byceps.services.site import site_service
from byceps.services.tournament.site_paths import build_site_ranking_path


def find_public_ranking_url(party: Any, tournament: Any) -> str | None:
    """Return the address of the ranking page on the party's website,
    if the party has one."""
    server_name = next(
        (
            site.server_name
            for site in site_service.get_sites_for_brand(party.brand_id)
            if _is_current_site_of_party(site, party.id)
        ),
        None,
    )
    if server_name is None:
        return None

    return f'https://{server_name}{build_site_ranking_path(tournament.slug)}'


def _is_current_site_of_party(site: Any, party_id: Any) -> bool:
    return site.party_id == party_id and site.enabled and not site.archived
