"""
byceps.services.tournament.dbmodels.participant
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import ForeignKey, Index, UniqueConstraint
from sqlalchemy.types import UnicodeText, Uuid

from byceps.database import db
from byceps.services.tournament.models import (
    CheckinState,
    ParticipantID,
    ParticipantStatus,
    ParticipantType,
    RegistrationID,
    RegistrationState,
    TeamMemberID,
    TeamMemberRole,
    TournamentID,
)
from byceps.services.user.models import UserID


class DbTournamentParticipant(db.Model):
    __tablename__ = 'tournament_participants'
    __table_args__ = (
        UniqueConstraint('tournament_id', 'invite_code'),
        Index(
            'tournament_participants_tournament_user_idx',
            'tournament_id',
            'user_id',
        ),
    )

    id: Mapped[ParticipantID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    type: Mapped[str] = mapped_column(UnicodeText)
    user_id: Mapped[UserID | None] = mapped_column(Uuid, ForeignKey('users.id'))
    name: Mapped[str] = mapped_column(UnicodeText)
    logo_url: Mapped[str | None] = mapped_column(UnicodeText)
    manager_user_id: Mapped[UserID | None] = mapped_column(
        Uuid, ForeignKey('users.id')
    )
    checkin_state: Mapped[str] = mapped_column(UnicodeText)
    seed: Mapped[int | None]
    status: Mapped[str] = mapped_column(UnicodeText, index=True)
    invite_code: Mapped[str | None] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        participant_id: ParticipantID,
        tournament_id: TournamentID,
        type_: ParticipantType,
        name: str,
        created_at: datetime,
        *,
        user_id: UserID | None = None,
        logo_url: str | None = None,
        manager_user_id: UserID | None = None,
        checkin_state: CheckinState = CheckinState.pending,
        seed: int | None = None,
        status: ParticipantStatus = ParticipantStatus.forming,
        invite_code: str | None = None,
    ) -> None:
        self.id = participant_id
        self.tournament_id = tournament_id
        self.type = type_.value
        self.user_id = user_id
        self.name = name
        self.logo_url = logo_url
        self.manager_user_id = manager_user_id
        self.checkin_state = checkin_state.value
        self.seed = seed
        self.status = status.value
        self.invite_code = invite_code
        self.created_at = created_at


class DbTournamentTeamMember(db.Model):
    __tablename__ = 'tournament_team_members'
    __table_args__ = (UniqueConstraint('participant_id', 'user_id'),)

    id: Mapped[TeamMemberID] = mapped_column(Uuid, primary_key=True)
    participant_id: Mapped[ParticipantID] = mapped_column(
        Uuid,
        ForeignKey('tournament_participants.id'),
        index=True,
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    role: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        member_id: TeamMemberID,
        participant_id: ParticipantID,
        user_id: UserID,
        role: TeamMemberRole,
        created_at: datetime,
    ) -> None:
        self.id = member_id
        self.participant_id = participant_id
        self.user_id = user_id
        self.role = role.value
        self.created_at = created_at


class DbTournamentRegistration(db.Model):
    __tablename__ = 'tournament_registrations'
    __table_args__ = (UniqueConstraint('tournament_id', 'user_id'),)

    id: Mapped[RegistrationID] = mapped_column(Uuid, primary_key=True)
    tournament_id: Mapped[TournamentID] = mapped_column(
        Uuid,
        ForeignKey('tournaments.id'),
        index=True,
    )
    user_id: Mapped[UserID] = mapped_column(
        Uuid, ForeignKey('users.id'), index=True
    )
    state: Mapped[str] = mapped_column(UnicodeText)
    created_at: Mapped[datetime]

    def __init__(
        self,
        registration_id: RegistrationID,
        tournament_id: TournamentID,
        user_id: UserID,
        state: RegistrationState,
        created_at: datetime,
    ) -> None:
        self.id = registration_id
        self.tournament_id = tournament_id
        self.user_id = user_id
        self.state = state.value
        self.created_at = created_at
