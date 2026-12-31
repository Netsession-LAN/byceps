"""
The attacks on the uniqueness rules of the tournament tables (proof
N12): per rule, a world and the two actions that both try to write the
same key at the same time, and how many rows hold that key afterwards.

Where a key comes from randomness (the invite code; the logo file
names in `unique_attacks_logos.py`), both actions are made to draw the same value – the rule
has to hold even then. The second draw of an action is random again,
so a retry can succeed.

The slot rule `tournament_match_slots: unique(match_id, slot_no)` can
only be reached through the generation of the same stage: slots are
only written together with their match, in the same transaction.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import secrets
import threading
from typing import Any

from sqlalchemy import func, select

from byceps.database import db
from byceps.services.tournament import (
    match_generation,
    registration_service,
    result_service,
    stage_service,
    team_captain_service,
    team_invite_service,
    tournament_admin_service,
    tournament_category_service,
    tournament_lifecycle_service,
    tournament_prize_service,
    tournament_rule_template_service,
    tournament_service,
)
from byceps.services.tournament.dbmodels import (
    DbTournament,
    DbTournamentAdmin,
    DbTournamentCategory,
    DbTournamentMatch,
    DbTournamentMatchResult,
    DbTournamentMatchSlot,
    DbTournamentParticipant,
    DbTournamentPrize,
    DbTournamentRegistration,
    DbTournamentResultReportReceipt,
    DbTournamentRuleTemplate,
    DbTournamentStage,
    DbTournamentTeamMember,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    RuleTemplateBodyFormat,
    StageType,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token

from .permission_world import create_tournament, invite_code, match_of


@dataclass(frozen=True, kw_only=True)
class Attack:
    actions: list[Callable[[], Any]]
    count: Callable[[], int]  # rows that hold the attacked key


def _count(model, **key) -> Callable[[], int]:
    def count() -> int:
        db.session.expire_all()
        return db.session.scalar(
            select(func.count()).select_from(model).filter_by(**key)
        )

    return count


def twice(action: Callable[[], Any]) -> list[Callable[[], Any]]:
    return [action, action]


class SameFirstDraw:
    """Stands in for a source of fresh values: the first draw of every
    thread gives the same value, later draws fresh ones."""

    def __init__(self, first, fresh: Callable[[], Any]) -> None:
        self._first = first
        self._fresh = fresh
        self._local = threading.local()

    def __call__(self, *args, **kwargs):
        if getattr(self._local, 'drawn', False):
            return self._fresh()
        self._local.drawn = True
        return self._first


class _SameFirstSecrets:
    def __init__(self, code: str) -> None:
        self.token_hex = SameFirstDraw(code, lambda: secrets.token_hex(6))


# --- party objects ----------------------------------------------------------------


def _admins(env, monkeypatch) -> Attack:
    tournament = create_tournament(
        env.site_party, env.cast.admin, RegistrationMode.solo
    )
    referee = env.cast.roles['referee_not_participating']
    return Attack(
        actions=twice(
            lambda: tournament_admin_service.set_tournament_admin_user_ids(
                env.site_party.id, tournament.id, {referee.id}, env.cast.admin
            )
        ),
        count=_count(
            DbTournamentAdmin,
            tournament_id=tournament.id,
            user_id=referee.id,
        ),
    )


def _category(env, monkeypatch) -> Attack:
    party_id, title = env.parties[0].id, 'Category ' + generate_token()
    return Attack(
        actions=twice(
            lambda: tournament_category_service.create_tournament_category(
                party_id, title
            )
        ),
        count=_count(
            DbTournamentCategory,
            party_id=party_id,
            title=title,
        ),
    )


def _rule_template(env, monkeypatch) -> Attack:
    party_id, slug = env.parties[0].id, 'rules-' + generate_token(8).lower()
    service = tournament_rule_template_service
    return Attack(
        actions=twice(
            lambda: service.create_tournament_rule_template(
                party_id,
                slug,
                'Rules',
                RuleTemplateBodyFormat.markdown,
                'Be fair',
            )
        ),
        count=_count(DbTournamentRuleTemplate, party_id=party_id, slug=slug),
    )


def _tournament(env, monkeypatch) -> Attack:
    party_id, slug = env.parties[0].id, 'same-' + generate_token(8).lower()
    fields = TournamentFieldValues(
        title='Same ' + generate_token(6),
        mode=TournamentMode.duel,
        registration_mode=RegistrationMode.solo,
        starts_at=datetime.utcnow() + timedelta(hours=4),
    )
    return Attack(
        actions=twice(
            lambda: tournament_service.create_tournament(
                party_id, slug, env.cast.admin, fields
            )
        ),
        count=_count(DbTournament, party_id=party_id, slug=slug),
    )


# --- tournament objects ---------------------------------------------------------


def _prize(env, monkeypatch) -> Attack:
    tournament = create_tournament(
        env.site_party, env.cast.admin, RegistrationMode.solo
    )
    return Attack(
        actions=twice(
            lambda: tournament_prize_service.create_tournament_prize(
                tournament.id, 1, RuleTemplateBodyFormat.markdown, 'A trophy'
            )
        ),
        count=_count(
            DbTournamentPrize,
            tournament_id=tournament.id,
            position=1,
        ),
    )


def _stage(env, monkeypatch) -> Attack:
    tournament = create_tournament(
        env.site_party, env.cast.admin, RegistrationMode.solo
    )
    details = stage_service.StageDetails(
        type=StageType.single_elimination, name='Same', settings={}
    )
    return Attack(
        actions=twice(
            lambda: stage_service.create_stage(
                env.site_party.id, tournament.id, details, env.cast.admin
            )
        ),
        count=_count(
            DbTournamentStage, tournament_id=tournament.id, order_no=1
        ),
    )


def _registration(env, monkeypatch) -> Attack:
    tournament = create_tournament(
        env.site_party, env.cast.admin, RegistrationMode.solo
    )
    user = env.cast.players['x1']
    return Attack(
        actions=twice(
            lambda: registration_service.register_user(
                env.site_party.id, tournament.id, user
            )
        ),
        count=lambda: registration_count(tournament.id, user.id),
    )


def registration_count(tournament_id, user_id) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(DbTournamentRegistration)
        .filter_by(tournament_id=tournament_id, user_id=user_id)
    )


def _invite_code(env, monkeypatch) -> Attack:
    tournament = create_tournament(
        env.site_party, env.cast.admin, RegistrationMode.team
    )
    code = secrets.token_hex(6)
    monkeypatch.setattr(
        registration_service, 'secrets', _SameFirstSecrets(code)
    )
    captains = [env.cast.players['x1'], env.cast.players['y1']]
    return Attack(
        actions=[
            lambda captain=captain: (
                team_captain_service.create_team_for_captain(
                    env.site_party.id,
                    tournament.id,
                    captain,
                    'T ' + generate_token(),
                )
            )
            for captain in captains
        ],
        count=_count(
            DbTournamentParticipant,
            tournament_id=tournament.id,
            invite_code=code,
        ),
    )


def _team_member(env, monkeypatch) -> Attack:
    party_id = env.site_party.id
    tournament = create_tournament(
        env.site_party, env.cast.admin, RegistrationMode.team
    )
    team = team_captain_service.create_team_for_captain(
        party_id, tournament.id, env.cast.players['y1'], 'T ' + generate_token()
    ).unwrap()
    code, user = invite_code(team.id), env.cast.players['y2']
    return Attack(
        actions=twice(
            lambda: team_invite_service.join_team_by_invite_code(
                party_id, tournament.id, code, user
            )
        ),
        count=_count(
            DbTournamentTeamMember, participant_id=team.id, user_id=user.id
        ),
    )


# --- matches ------------------------------------------------------------------------


def _published_duel(env, *, generate: bool):
    """A published solo tournament of two players with one stage."""
    party, admin = env.site_party, env.cast.admin
    tournament = create_tournament(party, admin, RegistrationMode.solo)
    players = [env.cast.players['x1'], env.cast.players['x2']]
    ids = [
        registration_service.register_user(party.id, tournament.id, p)
        .unwrap()
        .id
        for p in players
    ]
    stage = stage_service.create_stage(
        party.id,
        tournament.id,
        stage_service.StageDetails(
            type=StageType.single_elimination,
            name='Stage',
            settings={'result_report_mode': 'both_must_confirm'},
        ),
        admin,
    ).unwrap()
    tournament_lifecycle_service.publish_tournament(
        party.id, tournament.id, admin
    ).unwrap()
    if generate:
        match_generation.generate_stage_matches(
            party.id, tournament.id, stage.id, admin
        ).unwrap()
    return tournament, stage, players, ids


def _generation(count_model) -> Callable:
    def attack(env, monkeypatch) -> Attack:
        tournament, stage, _, _ = _published_duel(env, generate=False)
        return Attack(
            actions=twice(
                lambda: match_generation.generate_stage_matches(
                    env.site_party.id, tournament.id, stage.id, env.cast.admin
                )
            ),
            count=lambda: count_model(stage.id),
        )

    return attack


def _first_round_matches(stage_id) -> int:
    """Matches of round 1, number 1 (one match in a duel of two)."""
    return _count(
        DbTournamentMatch, stage_id=stage_id, round_no=1, match_no=1
    )()


def _first_match_slots(stage_id) -> int:
    """The most slots sharing a match and a number in the stage."""
    db.session.expire_all()
    per_key = (
        select(func.count().label('rows'))
        .select_from(DbTournamentMatchSlot)
        .join(DbTournamentMatch)
        .filter(DbTournamentMatch.stage_id == stage_id)
        .group_by(DbTournamentMatchSlot.match_id, DbTournamentMatchSlot.slot_no)
        .subquery()
    )
    return db.session.scalar(select(func.max(per_key.c.rows))) or 0


def _report(env, tournament, match, user, winner_slot, key):
    points = {'1': 1, '2': 1}
    points[str(winner_slot)] = 2
    return result_service.report_result(
        env.site_party.id,
        tournament.id,
        match.id,
        result_service.ResultSubmission(
            actor_user_id=user.id,
            idempotency_key=key,
            winner_slot=winner_slot,
            score={'display': f'{points["1"]}:{points["2"]}', 'slots': points},
        ),
    )


def _reports(env, *, same_key: bool) -> tuple[list, Any]:
    tournament, _, players, ids = _published_duel(env, generate=True)
    match = match_of(env.site_party, tournament, ids[0])
    reporters = players if not same_key else [players[0], players[0]]
    key = 'same-' + generate_token()
    actions = [
        lambda user=user, number=number: _report(
            env, tournament, match, user, 1,
            key if same_key else f'{key}-{number}',
        )
        for number, user in enumerate(reporters)
    ]  # fmt: skip
    return actions, match


def _match_result(env, monkeypatch) -> Attack:
    actions, match = _reports(env, same_key=False)
    return Attack(
        actions=actions,
        count=_count(DbTournamentMatchResult, match_id=match.id),
    )


def _receipt(env, monkeypatch) -> Attack:
    actions, match = _reports(env, same_key=True)
    return Attack(
        actions=actions,
        count=_count(DbTournamentResultReportReceipt, match_id=match.id),
    )


OBJECT_ATTACKS: dict[str, Callable[..., Attack]] = {
    'tournament_admins: unique(tournament_id, user_id)': _admins,
    'tournament_categories: unique(party_id, title)': _category,
    'tournament_match_results: unique index(match_id)': _match_result,
    'tournament_match_slots: unique(match_id, slot_no)': _generation(
        _first_match_slots
    ),
    'tournament_matches: unique(stage_id, round_no, match_no)': _generation(
        _first_round_matches
    ),
    'tournament_participants: unique(tournament_id, invite_code)': _invite_code,
    'tournament_prizes: unique(tournament_id, position)': _prize,
    'tournament_registrations: unique(tournament_id, user_id)': _registration,
    'tournament_result_report_receipts: unique(match_id, idempotency_key)': (
        _receipt
    ),
    'tournament_rule_templates: unique(party_id, slug)': _rule_template,
    'tournament_stages: unique(tournament_id, order_no)': _stage,
    'tournament_team_members: unique(participant_id, user_id)': _team_member,
    'tournaments: unique(party_id, slug)': _tournament,
}
