"""
Recipes of the table "tournament situation × action" (state tables): the
admin actions on the tournament – settings, publication, start, undo
the start, close, cancel, delete – and its prizes.

The admin actions go to the solo tournament; the form of a settings
section is loaded from the settings tab like a browser does and sent
back with the field of the variant changed.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from werkzeug.datastructures import MultiDict

from byceps.services.tournament import tournament_prize_service
from byceps.services.tournament.models import RuleTemplateBodyFormat

from tests.helpers import generate_token, http_client
from tests.integration.blueprints.admin.tournament.page_fixtures import (
    _FormExtractor,
)

from .state_recipes_situation import (
    Context,
    Probe,
    Recipe,
    admin_post,
    admin_url,
)
from .state_recipes_situation_prep import (
    add_source_stage,
    drop_stages,
    ensure_stage,
    enter_result,
    remove_participant,
    solo_match,
    tournament_row,
)
from .state_world import ENDED, as_draft, write_fields


ADMIN_PUBLISH = 'admin.publish'


# --- settings -----------------------------------------------------------------


def _settings_form(ctx: Context, tournament, section: str, overrides: dict):
    """The fields of the section's form as the settings tab shows them,
    with the overrides."""
    with http_client(ctx.env.apps['admin'], user_id=ctx.admin.id) as client:
        page = client.get(admin_url(ctx, tournament, '?tab=settings'))
    parser = _FormExtractor()
    parser.feed(page.get_data(as_text=True))
    action = f'/tournaments/{tournament.id}/settings/{section}'
    fields = next(
        (f['fields'] for f in parser.forms if f['action'].endswith(action)),
        [],
    )
    data = MultiDict(fields)
    for key, value in overrides.items():
        data.setlist(key, [value])
    return data


def _update(ctx: Context, section: str, overrides: dict, effect=None):
    solo = ctx.world.solo
    data = _settings_form(ctx, solo, section, overrides)
    return admin_post(ctx, solo, f'/settings/{section}', data, effect)


def _update_title(ctx: Context) -> Probe:
    title = 'Renamed ' + generate_token(6)
    return _update(
        ctx,
        'general',
        {'title': title},
        lambda c, _: tournament_row(c.world.solo).title == title,
    )


def _without_participants(ctx: Context) -> None:
    """The registration mode may change only without active
    participants: in a draft, both players are removed first."""
    if ctx.is_draft:
        for key in ('S', 'O'):
            remove_participant(
                ctx, ctx.world.solo, ctx.world.participant_ids[key]
            )


def _update_registration_mode(ctx: Context) -> Probe:
    def effect(c, _):
        mode = tournament_row(c.world.solo).registration_mode
        return mode == 'team'

    return _update(
        ctx,
        'registration',
        {'registration_mode': 'team', 'team_size': '2'},
        effect,
    )


def _update_checkin_times_reversed(ctx: Context) -> Probe:
    return _update(
        ctx,
        'checkin',
        {
            'use_checkin': 'y',
            'checkin_open_at': '2027-01-02T12:00',
            'checkin_close_at': '2027-01-02T11:00',
        },
    )


# --- lifecycle --------------------------------------------------------------


def _status_is(status: str):
    return lambda c, _: tournament_row(c.world.solo).status == status


def _publish(ctx: Context) -> Probe:
    return admin_post(ctx, ctx.world.solo, '/publish', None, _status_is('live'))


def _prepare_stage(ctx: Context) -> None:
    ensure_stage(ctx, ctx.world.solo)


def _prepare_no_stage(ctx: Context) -> None:
    drop_stages(ctx.world.solo)


def _prepare_group_stage_alone(ctx: Context) -> None:
    """The only stage is a group stage; no stage takes its best."""
    drop_stages(ctx.world.solo)
    add_source_stage(ctx, ctx.world.solo)


def _prepare_one_ready(ctx: Context) -> None:
    ensure_stage(ctx, ctx.world.solo)
    remove_participant(ctx, ctx.world.solo, ctx.world.participant_ids['O'])


def _unpublish(ctx: Context) -> Probe:
    return admin_post(
        ctx, ctx.world.solo, '/unpublish', None, _status_is('draft')
    )


def _prepare_result(ctx: Context) -> None:
    """A reported result, where the situation has played matches."""
    if ctx.base == 'live_playing':
        enter_result(ctx, ctx.world.solo, solo_match(ctx))


def _close(ctx: Context) -> Probe:
    return admin_post(ctx, ctx.world.solo, '/close', None, _status_is('closed'))


def _cancel(ctx: Context) -> Probe:
    return admin_post(
        ctx, ctx.world.solo, '/cancel', None, _status_is('canceled')
    )


def _delete(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        '/delete',
        None,
        lambda c, _: tournament_row(c.world.solo) is None,
    )


# --- prizes -------------------------------------------------------------------


def _prizes(ctx: Context) -> list:
    return tournament_prize_service.get_tournament_prizes_for_tournament(
        ctx.world.solo.id
    )


def _prepare_prize(ctx: Context) -> None:
    with as_draft(ctx.world.solo, only=ENDED):
        ctx.made['prize'] = tournament_prize_service.create_tournament_prize(
            ctx.world.solo.id, 1, RuleTemplateBodyFormat.markdown, 'A trophy'
        ).unwrap()


def _prize_data(position: int) -> dict:
    return {
        'position': str(position),
        'body_format': 'markdown',
        'body': f'Prize {position}',
    }


def _prize_create(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        '/prizes',
        _prize_data(7),
        lambda c, _: 7 in {prize.position for prize in _prizes(c)},
    )


def _prize_update(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/prizes/{ctx.made["prize"].id}',
        _prize_data(8),
        lambda c, _: 8 in {prize.position for prize in _prizes(c)},
    )


def _prize_delete(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        f'/prizes/{ctx.made["prize"].id}/delete',
        None,
        lambda c, _: not _prizes(c),
    )


# --- publication ------------------------------------------------------------


def _hide(ctx: Context) -> None:
    """Hidden, registration closed – as a new tournament is (only where
    the situation itself is a draft; the other situations stay)."""
    if ctx.is_draft:
        write_fields(ctx.world.solo, visible_on_site=False)


def _publication_is(published: bool):
    def effect(c, _):
        row = tournament_row(c.world.solo)
        return (
            row.visible_on_site == published
            and row.registration_open == published
        )

    return effect


def _open_registration(ctx: Context) -> Probe:
    return admin_post(
        ctx, ctx.world.solo, '/open_registration', None, _publication_is(True)
    )


def _withdraw_publication(ctx: Context) -> Probe:
    return admin_post(
        ctx,
        ctx.world.solo,
        '/withdraw_publication',
        None,
        _publication_is(False),
    )


SETTINGS = 'admin.settings_update'
CHECKIN_TIMES_REVERSED = (
    'section checkin: times reversed (start >= end or end > tournament start)'
)

TOURNAMENT_RECIPES = {
    (SETTINGS, 'section general: title'): Recipe(act=_update_title),
    (SETTINGS, 'section registration: registration mode team'): Recipe(
        act=_update_registration_mode, prepare=_without_participants
    ),
    (SETTINGS, CHECKIN_TIMES_REVERSED): Recipe(
        act=_update_checkin_times_reversed
    ),
    ('admin.open_registration', ''): Recipe(
        act=_open_registration, prepare=_hide
    ),
    ('admin.withdraw_publication', ''): Recipe(act=_withdraw_publication),
    (ADMIN_PUBLISH, '>= 1 stage and >= 2 ready participants'): Recipe(
        act=_publish, prepare=_prepare_stage
    ),
    (ADMIN_PUBLISH, 'no stage'): Recipe(
        act=_publish, prepare=_prepare_no_stage
    ),
    (ADMIN_PUBLISH, 'a group stage no other stage takes the best of'): (
        Recipe(act=_publish, prepare=_prepare_group_stage_alone)
    ),
    (ADMIN_PUBLISH, 'fewer than 2 ready participants'): Recipe(
        act=_publish, prepare=_prepare_one_ready
    ),
    ('admin.unpublish', 'no result reported'): Recipe(act=_unpublish),
    ('admin.unpublish', 'at least one result reported'): Recipe(
        act=_unpublish, prepare=_prepare_result, before_end=True
    ),
    ('admin.close', ''): Recipe(act=_close),
    ('admin.cancel', ''): Recipe(act=_cancel),
    ('admin.delete', ''): Recipe(act=_delete),
    ('admin.tournament_prize_create', ''): Recipe(act=_prize_create),
    ('admin.tournament_prize_update', ''): Recipe(
        act=_prize_update, prepare=_prepare_prize
    ),
    ('admin.tournament_prize_delete', ''): Recipe(
        act=_prize_delete, prepare=_prepare_prize
    ),
}
