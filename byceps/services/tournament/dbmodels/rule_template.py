"""
byceps.services.tournament.dbmodels.rule_template
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.tournament.models import (
    RuleTemplateBodyFormat,
    TournamentRuleTemplateID,
)


class DbTournamentRuleTemplate(db.Model):
    __tablename__ = 'tournament_rule_templates'
    __table_args__ = (UniqueConstraint('party_id', 'slug'),)

    id: Mapped[TournamentRuleTemplateID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    slug: Mapped[str] = mapped_column(UnicodeText)
    title: Mapped[str] = mapped_column(UnicodeText)
    body_format: Mapped[str] = mapped_column(UnicodeText)
    body: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]
    updated_at: Mapped[datetime]

    def __init__(
        self,
        rule_template_id: TournamentRuleTemplateID,
        party_id: PartyID,
        slug: str,
        title: str,
        body_format: RuleTemplateBodyFormat,
        body: str,
        created_at: datetime,
    ) -> None:
        self.id = rule_template_id
        self.party_id = party_id
        self.slug = slug
        self.title = title
        self.body_format = body_format.value
        self.body = body
        self.created_at = created_at
        self.updated_at = created_at
