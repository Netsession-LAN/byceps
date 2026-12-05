"""
byceps.services.tournament.tournament_copy_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Copy a tournament of the party: its settings and its structure (the
stages, their links and settings, the rounds and races of FlatOut 2
stages), without participants, matches, results and round times. The copy is a hidden draft with the
registration closed.

What extensions store of their own (in their tables) is not copied; they
can do that on the signal `tournament_copied`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from flask_babel import gettext

from byceps.database import db
from byceps.services.party.models import PartyID
from byceps.services.user.models import User
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import DbTournamentStage
from .models import (
    AuditObject,
    Stage,
    StageID,
    Tournament,
    TournamentID,
)
from .service_helpers import append_audit_log, db_tournament_to_model
from .signals import tournament_copied
from .tournament_queries import get_stages_for_tournament
from .tournament_service import (
    find_tournament_by_slug_for_party,
    find_tournament_for_party,
)
from .tourney_tournament_fields import (
    build_db_tournament,
    TournamentFieldValues,
)
from .unique_commit import commit_unless_taken


# Stages the drawing creates (the groups of a preliminary round) are
# not part of the structure.
_DRAWN_STAGE_ROLES = frozenset(['preliminary_group'])

# Settings that the drawing or the setup of the matches writes: who plays
# where, and the split of a preliminary round into its groups.
_DRAWN_SETTING_KEYS = frozenset(
    [
        'builder_materialized_group_stage_ids',
        'builder_materialized_qualifiers_per_group',
        'builder_fixed_participant_ids',
        'builder_name_before_split',
        'host_participant_id',
        'flatout2_match_blueprints',
        'flatout2_round_hosts',
    ]
)
_DRAWN_SETTING_PREFIXES = ('builder_resolved_',)


def copy_tournament(
    party_id: PartyID,
    source_tournament_id: TournamentID,
    initiator: User,
    *,
    title: str,
    slug: str,
) -> Result[Tournament, str]:
    """Create a copy of the tournament with the given title and slug."""
    source = find_tournament_for_party(party_id, source_tournament_id)
    if source is None:
        return Err(gettext('Unknown tournament.'))

    if find_tournament_by_slug_for_party(party_id, slug) is not None:
        return Err(_slug_taken_message())

    now = datetime.utcnow()
    db_tournament = build_db_tournament(
        party_id, source.category_id, slug, _copied_values(source, title), now
    )
    db.session.add(db_tournament)

    stages = get_stages_for_tournament(party_id, source.id)
    for db_stage in build_copied_stages(stages, db_tournament.id, now):
        db.session.add(db_stage)

    _append_copied_audit_log(initiator, db_tournament.id, source, slug, now)
    tournament_copied.send(
        None,
        source_tournament_id=source.id,
        db_tournament=db_tournament,
        initiator_id=initiator.id,
    )

    commit_result = commit_unless_taken(
        lambda: find_tournament_by_slug_for_party(party_id, slug) is not None,
        _slug_taken_message,
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())

    return Ok(db_tournament_to_model(db_tournament))


def _slug_taken_message() -> str:
    return gettext('This slug is already in use.')


def _copied_values(source: Tournament, title: str) -> TournamentFieldValues:
    return TournamentFieldValues(
        mode=source.mode,
        registration_mode=source.registration_mode,
        title=title,
        subtitle=source.subtitle,
        logo_url=source.logo_url,
        is_sponsored=source.is_sponsored,
        sponsor_logo_url=source.sponsor_logo_url,
        game=source.game,
        starts_at=source.starts_at,
        visible_on_site=False,
        registration_open=False,
        rules_page_slug=source.rules_page_slug,
        registration_deadline=source.registration_deadline,
        roster_lock_at=source.roster_lock_at,
        checkin_open_at=source.checkin_open_at,
        checkin_close_at=source.checkin_close_at,
        team_size=source.team_size,
        substitute_count=source.substitute_count,
        participant_limit=source.participant_limit,
        coin_cost=source.coin_cost,
        coin_refund_policy=source.coin_refund_policy,
        coin_charge_mode=source.coin_charge_mode,
    )


def build_copied_stages(
    stages: list[Stage], tournament_id: TournamentID, now: datetime
) -> list[DbTournamentStage]:
    """Return new draft stages with the structure of the given ones;
    links between them point to the new stages."""
    kept = [
        stage
        for stage in sorted(stages, key=lambda stage: stage.order_no)
        if (stage.settings or {}).get('builder_role') not in _DRAWN_STAGE_ROLES
    ]
    new_ids = {str(stage.id): str(generate_uuid7()) for stage in kept}
    return [
        DbTournamentStage(
            StageID(UUID(new_ids[str(stage.id)])),
            tournament_id,
            order_no,
            stage.type,
            _copied_name(stage),
            now,
            settings_json=copy_stage_settings(stage.settings or {}, new_ids),
        )
        for order_no, stage in enumerate(kept, start=1)
    ]


def _copied_name(stage: Stage) -> str:
    """The name of the stage before the drawing split it into groups."""
    settings = stage.settings or {}
    if settings.get('builder_role') != 'preliminary' or not settings.get(
        'builder_materialized_group_stage_ids'
    ):
        return stage.name
    return settings.get('builder_name_before_split') or gettext(
        'Preliminary round'
    )


def copy_stage_settings(
    settings: dict[str, Any], new_ids: dict[str, str]
) -> dict[str, Any]:
    """Return the settings without what the drawing wrote; stage IDs
    are replaced by those of the copies."""
    settings = _undo_group_split(settings)
    return {
        key: _replace_ids(value, new_ids)
        for key, value in settings.items()
        if key not in _DRAWN_SETTING_KEYS
        and not key.startswith(_DRAWN_SETTING_PREFIXES)
    }


def _undo_group_split(settings: dict[str, Any]) -> dict[str, Any]:
    """The drawing of a preliminary round with groups points the main
    stage at the groups; the copy takes the best of the preliminary
    round again, per group and with the count of the stage builder."""
    preliminary_id = settings.get('builder_preliminary_stage_id')
    if not (
        preliminary_id and settings.get('builder_materialized_group_stage_ids')
    ):
        return settings

    return settings | {
        'qualifier_source_stage_ids': [preliminary_id],
        'qualifier_selection_mode': 'per_group',
        'qualifier_top_n': 1,
        'builder_auto_qualifier_count': True,
    }


def _replace_ids(value: Any, new_ids: dict[str, str]) -> Any:
    if isinstance(value, list):
        return [_replace_ids(item, new_ids) for item in value]
    if isinstance(value, dict):
        return {key: _replace_ids(item, new_ids) for key, item in value.items()}
    if isinstance(value, str):
        return new_ids.get(value, value)
    return value


def _append_copied_audit_log(
    initiator: User,
    tournament_id: TournamentID,
    source: Tournament,
    slug: str,
    now: datetime,
) -> None:
    append_audit_log(
        actor_user_id=initiator.id,
        subject=AuditObject(object_type='tournament', object_id=tournament_id),
        action='tournament_copied',
        payload={'source_tournament_id': str(source.id), 'slug': slug},
        created_at=now,
    )
