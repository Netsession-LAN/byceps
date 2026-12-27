"""
The stage level of the state tables (state × action): the team tournament of a
permission world with its stage in the state of a cell, and requests
whose refusal the admin may show in a page rendered again (not only
in a message for the next page).

A cell names the tournament (draft or live), the stage status and the
content of the stage (empty, drawn, with a result). The team
tournament starts while playing (stage drawn and live); the content
comes from the services (reset, admin result), the draft tournament
from taking it back to draft. What no service reaches is written
directly: a live stage in a draft tournament (taking it back sets its
stages to draft), a draft tournament with a result (taking it back is
refused then), a draft or closed stage with matches.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
import html
import re

from sqlalchemy import select, update

from byceps.database import db
from byceps.services.tournament import (
    generation_participants,
    tournament_lifecycle_service,
    tournament_queries,
)
from byceps.services.tournament.dbmodels import (
    DbTournamentMatch,
    DbTournamentStage,
)
from byceps.services.tournament.stage_reset import reset_stage

from tests.helpers import http_client

from .permission_requests import Call, build_url, perform, snapshot
from .state_requests import Observation, StateRequest, flashed_errors
from .state_world import build_situation, enter_admin_result, write_fields


_DANGER = re.compile(
    r'<div class="notification color-danger[^"]*">.*?'
    r'<div class="block-with-icon-body">(.*?)</div>',
    re.DOTALL,
)
_TAG = re.compile(r'<[^>]+>')
STAGE_RULE = (
    '/tournaments/for_party/<party_id>/tournaments/<tournament_id>'
    '/stages/<stage_id>'
)


@dataclass(frozen=True, kw_only=True)
class StageCell:
    world: object
    tournament: object
    stage_id: object
    written: tuple[str, ...]  # what was written directly


def build_stage_cell(env, row: dict) -> StageCell:
    world = build_situation(env.site_party, env.cast, 'live_playing')
    tournament = world.team
    stage_id = stage_ids(world.party, tournament)[0]
    status, content = row['state'].split('/')
    _fill(world, env.cast, stage_id, content)
    written = []
    if row['variant'].startswith('tournament draft'):
        written += _back_to_draft(world, env.cast, content)
    if stage_status(stage_id) != status:
        write_stage_status(stage_id, status)
        written.append(f'stage status {status}')
    db.session.expire_all()
    return StageCell(
        world=world,
        tournament=tournament,
        stage_id=stage_id,
        written=tuple(written),
    )


def _fill(world, cast, stage_id, content: str) -> None:
    if content == 'empty':
        reset_stage(
            world.party.id, world.team.id, stage_id, cast.admin
        ).unwrap()
    elif content == 'with_result':
        match = world.matches['team']
        enter_admin_result(world.party, world.team, match, cast.admin)


def _back_to_draft(world, cast, content: str) -> list[str]:
    if content == 'with_result':
        # Taking a tournament with results back to draft is refused.
        write_fields(world.team, status='draft')
        return ['tournament status draft']
    tournament_lifecycle_service.unpublish_tournament(
        world.party.id, world.team.id, cast.admin
    ).unwrap()
    return []


# --- reading and writing stages ---------------------------------------------------


def stage_ids(party, tournament) -> list:
    db.session.expire_all()
    stages = tournament_queries.get_stages_for_tournament(
        party.id, tournament.id
    )
    return [stage.id for stage in stages]


def db_stage(stage_id) -> DbTournamentStage | None:
    db.session.expire_all()
    return db.session.get(DbTournamentStage, stage_id)


def stage_status(stage_id) -> str | None:
    stage = db_stage(stage_id)
    return stage.status if stage is not None else None


def write_stage_status(stage_id, status: str) -> None:
    db.session.execute(
        update(DbTournamentStage).filter_by(id=stage_id).values(status=status)
    )
    db.session.commit()


def match_ids(stage_id) -> set:
    return set(
        db.session.scalars(
            select(DbTournamentMatch.id).filter_by(stage_id=stage_id)
        )
    )


# --- requests whose refusal may be rendered in the page ---------------------------


def observe_page_request(env, request: StateRequest, world) -> Observation:
    """Like `observe_request`, but a form rendered again with an error
    message counts as refused, too."""
    ids = (world.tournament_ids, world.party_ids)
    before = snapshot(*ids)
    user_id = request.user.id if request.user is not None else None
    with http_client(env.apps[request.app], user_id=user_id) as client:
        response = perform(client, request.call)
        errors = flashed_errors(client)
    if response.status_code == 200:
        errors += rendered_errors(response.get_data(as_text=True))
    effect = request.effect
    return Observation(
        status=response.status_code,
        errors=errors,
        changed=snapshot(*ids) != before,
        effect=None if effect is None else bool(effect(world)),
    )


def rendered_errors(body: str) -> list[str]:
    return [
        html.unescape(_TAG.sub('', text)).strip()
        for text in _DANGER.findall(body)
    ]


def stage_request(env, ids: tuple, path: str, data=None, effect=None):
    """An admin request to a stage; `ids`: party, tournament, stage."""
    party_id, tournament_id, stage_id = ids
    url = build_url(
        'admin',
        STAGE_RULE + path,
        {
            'party_id': party_id,
            'tournament_id': tournament_id,
            'stage_id': stage_id,
        },
    )
    return StateRequest(
        app='admin',
        user=env.cast.admin,
        call=Call(method='POST', url=url, data=data or {}),
        effect=effect,
    )


def post_stage(env, world, stage_id, path: str, data=None):
    """A request to a stage of the world's team tournament."""
    ids = (world.party.id, world.team.id, stage_id)
    request = stage_request(env, ids, path, data)
    return observe_page_request(env, request, world)


def generation_data(party, tournament, stage_id) -> dict:
    """The form of the admin: every participant it offers, seeded
    automatically."""
    offered = generation_participants.get_stage_generation_participants(
        party.id, tournament.id, stage_id
    )
    ids = [str(p.id) for p in offered.unwrap()] if offered.is_ok() else []
    return {'auto_seed_participant_ids': ids}


def generate_by_form(env, world, stage_id) -> Observation:
    data = generation_data(world.party, world.team, stage_id)
    return post_stage(env, world, stage_id, '/generate', data)
