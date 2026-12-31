"""
byceps.services.tournament.notifications.notification_labels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Match labels used in notifications (e.g. upper/lower bracket wording for double elimination).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import select

from byceps.database import db
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
)
from byceps.services.tournament.models import (
    MatchID,
    StageID,
)

from .notification_labels_brackets import (
    _assign_double_elimination_notification_brackets,
)


def build_double_elimination_notification_match_label(
    db_match: DbTournamentMatch,
    stage_id: StageID,
) -> str:
    db_stage_matches = db.session.scalars(
        select(DbTournamentMatch)
        .filter_by(stage_id=stage_id)
        .order_by(
            DbTournamentMatch.round_no.asc(),
            DbTournamentMatch.match_no.asc(),
        )
    ).all()
    if not db_stage_matches:
        return f'M #{db_match.match_no}'

    stage_match_ids = [db_stage_match.id for db_stage_match in db_stage_matches]
    db_stage_slots = db.session.scalars(
        select(DbTournamentMatchSlot)
        .filter(DbTournamentMatchSlot.match_id.in_(stage_match_ids))
        .order_by(
            DbTournamentMatchSlot.match_id.asc(),
            DbTournamentMatchSlot.slot_no.asc(),
        )
    ).all()

    labels_by_match_id = _build_double_elimination_notification_match_labels(
        db_stage_matches,
        _collect_incoming_by_match_id(db_stage_slots),
    )
    return labels_by_match_id.get(db_match.id, f'M #{db_match.match_no}')


def _collect_incoming_by_match_id(
    db_stage_slots: list[DbTournamentMatchSlot],
) -> dict[MatchID, list[tuple[MatchID, Any]]]:
    """Return the source matches (and outcomes) that feed each match."""
    source_match_id_by_slot_id = {
        db_slot.id: db_slot.match_id for db_slot in db_stage_slots
    }
    incoming_by_match_id: dict[MatchID, list[tuple[MatchID, Any]]] = (
        defaultdict(list)
    )
    for db_slot in db_stage_slots:
        if db_slot.source_match_slot_id is None:
            continue
        source_match_id = source_match_id_by_slot_id.get(
            db_slot.source_match_slot_id
        )
        if source_match_id is None:
            continue
        incoming_by_match_id[db_slot.match_id].append(
            (source_match_id, db_slot.source_outcome)
        )
    return incoming_by_match_id


def _build_double_elimination_notification_match_labels(
    db_stage_matches: list[DbTournamentMatch],
    incoming_by_match_id: dict[MatchID, list[tuple[MatchID, Any]]],
) -> dict[MatchID, str]:
    sorted_matches = sorted(
        db_stage_matches,
        key=lambda match: (match.round_no, match.match_no),
    )
    stage_match_ids = {match.id for match in db_stage_matches}
    bracket_by_match_id = _assign_double_elimination_notification_brackets(
        sorted_matches, stage_match_ids, incoming_by_match_id
    )

    labels_by_match_id = {
        match.id: f'M #{match.match_no}' for match in db_stage_matches
    }

    gf_matches = sorted(
        _select_notification_bracket_matches(
            sorted_matches, bracket_by_match_id, 'GF'
        ),
        key=lambda match: (match.round_no, match.match_no),
    )
    _label_notification_grand_final_matches(gf_matches, labels_by_match_id)

    for bracket in 'WB', 'LB':
        labels_by_match_id.update(
            _label_notification_bracket_matches(
                _select_notification_bracket_matches(
                    sorted_matches, bracket_by_match_id, bracket
                ),
                prefix=bracket,
                semi_prefix=f'{bracket} Semi',
                final_label=f'{bracket} Final',
            )
        )

    return labels_by_match_id


def _select_notification_bracket_matches(
    sorted_matches: list[DbTournamentMatch],
    bracket_by_match_id: dict[MatchID, str],
    bracket: str,
) -> list[DbTournamentMatch]:
    return [
        match
        for match in sorted_matches
        if bracket_by_match_id.get(match.id) == bracket
    ]


def _label_notification_grand_final_matches(
    gf_matches: list[DbTournamentMatch],
    labels_by_match_id: dict[MatchID, str],
) -> None:
    if not gf_matches:
        return

    if len(gf_matches) == 1:
        labels_by_match_id[gf_matches[0].id] = 'Grand Final'
    elif len(gf_matches) == 2:
        labels_by_match_id[gf_matches[0].id] = 'Grand Final'
        labels_by_match_id[gf_matches[1].id] = 'Double Grand Final'
    else:
        for index, match in enumerate(gf_matches, start=1):
            labels_by_match_id[match.id] = f'Grand Final #{index}'


def _label_notification_bracket_matches(
    matches: list[DbTournamentMatch],
    *,
    prefix: str,
    semi_prefix: str,
    final_label: str,
) -> dict[MatchID, str]:
    if not matches:
        return {}

    labels_by_match_id: dict[MatchID, str] = {}
    matches_by_round_no = _group_notification_matches_by_round_no(matches)

    sorted_round_nos = sorted(matches_by_round_no.keys())
    final_round_no = sorted_round_nos[-1]
    _label_notification_final_round_matches(
        matches_by_round_no[final_round_no], final_label, labels_by_match_id
    )

    semi_round_no = sorted_round_nos[-2] if len(sorted_round_nos) >= 2 else None
    if semi_round_no is not None:
        _label_notification_semi_round_matches(
            matches_by_round_no[semi_round_no], semi_prefix, labels_by_match_id
        )

    _label_remaining_notification_bracket_matches(
        matches_by_round_no, sorted_round_nos, prefix, labels_by_match_id
    )

    return labels_by_match_id


def _group_notification_matches_by_round_no(
    matches: list[DbTournamentMatch],
) -> dict[int, list[DbTournamentMatch]]:
    matches_by_round_no: dict[int, list[DbTournamentMatch]] = defaultdict(list)
    for match in matches:
        matches_by_round_no[match.round_no].append(match)
    return matches_by_round_no


def _label_notification_final_round_matches(
    round_matches: list[DbTournamentMatch],
    final_label: str,
    labels_by_match_id: dict[MatchID, str],
) -> None:
    final_round_matches = sorted(
        round_matches,
        key=lambda match: match.match_no,
    )
    for index, match in enumerate(final_round_matches, start=1):
        labels_by_match_id[match.id] = (
            final_label
            if len(final_round_matches) == 1
            else f'{final_label} #{index}'
        )


def _label_notification_semi_round_matches(
    round_matches: list[DbTournamentMatch],
    semi_prefix: str,
    labels_by_match_id: dict[MatchID, str],
) -> None:
    semi_matches = sorted(
        round_matches,
        key=lambda match: match.match_no,
    )
    for index, match in enumerate(semi_matches, start=1):
        labels_by_match_id[match.id] = f'{semi_prefix} #{index}'


def _label_remaining_notification_bracket_matches(
    matches_by_round_no: dict[int, list[DbTournamentMatch]],
    sorted_round_nos: list[int],
    prefix: str,
    labels_by_match_id: dict[MatchID, str],
) -> None:
    running_no = 1
    for round_no in sorted_round_nos:
        for match in sorted(
            matches_by_round_no[round_no],
            key=lambda current_match: current_match.match_no,
        ):
            if match.id in labels_by_match_id:
                continue
            labels_by_match_id[match.id] = f'{prefix} #{running_no}'
            running_no += 1
