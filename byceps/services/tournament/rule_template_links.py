"""
byceps.services.tournament.rule_template_links
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Tournaments refer to their rule template by slug, so renaming a template's
slug has to move those references along (or the tournaments silently lose
their rules).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from sqlalchemy import update

from byceps.database import db

from .dbmodels import (
    DbTournament,
    DbTournamentRuleTemplate,
)


def change_rule_template_slug(
    db_rule_template: DbTournamentRuleTemplate, new_slug: str
) -> None:
    old_slug = db_rule_template.slug
    if new_slug == old_slug:
        return

    db.session.execute(
        update(DbTournament)
        .where(DbTournament.party_id == db_rule_template.party_id)
        .where(DbTournament.rules_page_slug == old_slug)
        .values(rules_page_slug=new_slug)
    )
    db_rule_template.slug = new_slug
