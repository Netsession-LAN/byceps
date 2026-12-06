"""
byceps.services.tournament.dbmodels.category
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations


from sqlalchemy.ext.orderinglist import ordering_list
from sqlalchemy.orm import backref, Mapped, mapped_column, relationship
from sqlalchemy.schema import ForeignKey, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.party.dbmodels import DbParty
from byceps.services.party.models import PartyID
from byceps.services.tournament.models import TournamentCategoryID


class DbTournamentCategory(db.Model):
    __tablename__ = 'tournament_categories'
    __table_args__ = (UniqueConstraint('party_id', 'title'),)

    id: Mapped[TournamentCategoryID] = mapped_column(Uuid, primary_key=True)
    party_id: Mapped[PartyID] = mapped_column(
        UnicodeText, ForeignKey('parties.id'), index=True
    )
    party: Mapped[DbParty] = relationship(
        backref=backref(
            'tournament_categories',
            order_by='DbTournamentCategory.position',
            collection_class=ordering_list('position', count_from=1),
        ),
    )
    position: Mapped[int]
    title: Mapped[str] = mapped_column(UnicodeText)

    def __init__(
        self,
        category_id: TournamentCategoryID,
        party_id: PartyID,
        title: str,
    ) -> None:
        self.id = category_id
        self.party_id = party_id
        self.title = title
