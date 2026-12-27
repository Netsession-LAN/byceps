"""
byceps.services.tournament.best_of.roles
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Which matches of a knockout stage are semi-finals or finals, taken from
how the matches feed each other.

A match without a source in the stage is in the winner bracket; one fed
by a loser is in the loser bracket (a match for 3rd place, too); one
fed by both brackets is a grand final. In the winner bracket, the last
round is the final and the one before it the semi-final; the last round
of the loser bracket counts as a semi-final, a grand final as a final.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import MatchID, StageID

from .settings import ROLE_FINAL, ROLE_SEMI


WINNER_BRACKET = 'winner'
LOSER_BRACKET = 'loser'
GRAND_FINAL = 'grand_final'


@dataclass(frozen=True, kw_only=True)
class MatchNode:
    id: MatchID
    round_no: int
    # The matches of the stage that feed this one, with their outcome
    # (`winner` or `loser`).
    sources: tuple[tuple[MatchID, str], ...]


def get_match_roles(stage_id: StageID) -> dict[MatchID, str]:
    """Return the role (`semi` or `final`) of the matches that have one."""
    return assign_roles(_load_match_nodes(stage_id))


def assign_roles(nodes: list[MatchNode]) -> dict[MatchID, str]:
    brackets = assign_brackets(nodes)
    roles: dict[MatchID, str] = {}
    for bracket, last_role, before_last_role in (
        (WINNER_BRACKET, ROLE_FINAL, ROLE_SEMI),
        (LOSER_BRACKET, ROLE_SEMI, None),
        (GRAND_FINAL, ROLE_FINAL, ROLE_FINAL),
    ):
        members = [node for node in nodes if brackets.get(node.id) == bracket]
        roles.update(_roles_by_round(members, last_role, before_last_role))
    return roles


def _roles_by_round(
    nodes: list[MatchNode], last_role: str, before_last_role: str | None
) -> dict[MatchID, str]:
    round_nos = sorted({node.round_no for node in nodes}, reverse=True)
    role_by_round_no = dict(
        zip(round_nos, (last_role, before_last_role), strict=False)
    )
    return {
        node.id: role
        for node in nodes
        if (role := role_by_round_no.get(node.round_no)) is not None
    }


def assign_brackets(nodes: list[MatchNode]) -> dict[MatchID, str]:
    """Return the bracket of each match, derived until nothing changes."""
    brackets: dict[MatchID, str] = {}
    changed = True
    while changed:
        changed = False
        for node in nodes:
            bracket = _derive_bracket(node, brackets)
            if bracket is not None and brackets.get(node.id) != bracket:
                brackets[node.id] = bracket
                changed = True
    return brackets


_BRACKET_BY_SOURCE_BRACKETS = {
    frozenset([WINNER_BRACKET]): WINNER_BRACKET,
    frozenset([LOSER_BRACKET]): LOSER_BRACKET,
    frozenset([WINNER_BRACKET, LOSER_BRACKET]): GRAND_FINAL,
}


def _derive_bracket(
    node: MatchNode, brackets: dict[MatchID, str]
) -> str | None:
    if not node.sources:
        return WINNER_BRACKET

    source_brackets = {brackets.get(match_id) for match_id, _ in node.sources}
    source_brackets.discard(None)
    if GRAND_FINAL in source_brackets:
        return GRAND_FINAL
    if any(outcome == 'loser' for _, outcome in node.sources):
        return LOSER_BRACKET
    return _BRACKET_BY_SOURCE_BRACKETS.get(frozenset(source_brackets))


def _load_match_nodes(stage_id: StageID) -> list[MatchNode]:
    db_matches = db.session.scalars(
        select(DbTournamentMatch).filter_by(stage_id=stage_id)
    ).all()
    db_slots = _load_slots(db_match.id for db_match in db_matches)
    match_id_by_slot_id = {slot.id: slot.match_id for slot in db_slots}

    sources_by_match_id: dict[MatchID, list[tuple[MatchID, str]]] = {}
    for slot in db_slots:
        source_match_id = match_id_by_slot_id.get(slot.source_match_slot_id)
        if source_match_id is not None:
            sources_by_match_id.setdefault(slot.match_id, []).append(
                (source_match_id, slot.source_outcome)
            )

    return [
        MatchNode(
            id=db_match.id,
            round_no=db_match.round_no,
            sources=tuple(sources_by_match_id.get(db_match.id, [])),
        )
        for db_match in db_matches
    ]


def _load_slots(match_ids: Iterable[MatchID]) -> list[DbTournamentMatchSlot]:
    match_ids = list(match_ids)
    if not match_ids:
        return []

    return list(
        db.session.scalars(
            select(DbTournamentMatchSlot).filter(
                DbTournamentMatchSlot.match_id.in_(match_ids)
            )
        ).all()
    )
