"""
The requests of the state table "party × action": categories, coins,
rule templates, logos and creating a tournament, each in a party of its
own (with a category, a rule template and a logo of each kind,
`permission_objects.party_objects`). Sent by an admin with
`tournament.view` and `tournament.manage`.

A recipe names the request, the requests before it in the same
session and the effect an allowed action must have (a check on the
response and the stored state). Where the table calls a redirect a
refusal, the recipe says so (`refusal`).

"Used by a tournament": a draft tournament of the party uses the
category, logo or rule template. The rule template is checked on the
rules page of the website, so its recipe works in the party of the
site.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from io import BytesIO

from PIL import Image

from byceps.services.tournament import (
    coin_service,
    logo_service,
    tournament_category_service,
    tournament_rule_template_service,
    tournament_service,
)
from byceps.services.tournament.models import (
    CoinLedgerEntryKind,
    RegistrationMode,
    RuleTemplateBodyFormat,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token, http_client

from .permission_objects import party_objects
from .permission_requests import BASE_URLS, Call, build_url


USED_BY_A_TOURNAMENT = 'used by a tournament'
ADMIN = '/tournaments'
LOGO_KINDS = {'tournament_logo': 'tournament', 'sponsor_logo': 'sponsor'}


@dataclass(frozen=True, kw_only=True)
class PartyContext:
    env: object  # `PermissionEnv`
    party: object
    objects: dict  # IDs of the party objects
    token: str


@dataclass(frozen=True, kw_only=True)
class PartyAction:
    call: Call
    prepare: list = field(default_factory=list)
    effect: Callable | None = None  # (response, changed) → bool
    refusal: Callable | None = None  # response → texts of a refusal
    tournament_ids: set = field(default_factory=set)


def party_context(env, party) -> PartyContext:
    return PartyContext(
        env=env,
        party=party,
        objects=party_objects(party, env.cast.admin),
        token=generate_token(8).lower(),
    )


def action_for(context: PartyContext, row: dict) -> PartyAction:
    short = row['action'].removeprefix('admin.')
    for prefix, kind in LOGO_KINDS.items():
        if short.startswith(prefix):
            operation = short.removeprefix(prefix + '_')
            return LOGO_RECIPES[operation](context, kind, row['variant'])
    from .state_recipes_party_create import CREATE_RECIPES  # needs this module

    recipe = RECIPES.get(short) or CREATE_RECIPES[short]
    return recipe(context, row['variant'])


def _post(path: str, data: dict | None = None, **values) -> Call:
    url = build_url('admin', ADMIN + path, values)
    return Call(method='POST', url=url, data=data)


def _tournament(context: PartyContext, party=None, category_id=None, **fields):
    """A draft tournament of the party with the fields given."""
    party = party or context.party
    return tournament_service.create_tournament(
        party.id,
        'used-' + generate_token(8).lower(),
        context.env.cast.admin,
        TournamentFieldValues(
            title='Used ' + generate_token(6),
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
            **fields,
        ),
        category_id=category_id,
    ).unwrap()


# --- categories -----------------------------------------------------------------


def _category_create(context: PartyContext, variant: str) -> PartyAction:
    title = 'New category ' + context.token
    return PartyAction(
        call=_post(
            '/for_party/<party_id>/categories',
            {'title': title},
            party_id=context.party.id,
        ),
        effect=lambda response, changed: (
            title in [category.title for category in _categories(context)]
        ),
    )


def _category_update(context: PartyContext, variant: str) -> PartyAction:
    category_id = context.objects['category_id']
    title = 'Renamed category ' + context.token
    ids = set()
    if variant == USED_BY_A_TOURNAMENT:
        ids = {_tournament(context, category_id=category_id).id}
    return PartyAction(
        call=_post(
            '/categories/<uuid:category_id>',
            {'title': title},
            category_id=category_id,
        ),
        effect=lambda response, changed: _category_title(category_id) == title,
        tournament_ids=ids,
    )


def _category_move(direction: str) -> Callable:
    offset = -1 if direction == 'up' else 1

    def recipe(context: PartyContext, variant: str) -> PartyAction:
        categories = _three_categories(context)
        index = {
            'middle position': 1,
            'already at the top': 0,
            'already at the bottom': 2,
        }[variant]
        category_id = categories[index]
        return PartyAction(
            call=_post(
                f'/categories/<uuid:category_id>/{direction}',
                category_id=category_id,
            ),
            effect=lambda response, changed: (
                _category_ids(context).index(category_id) == index + offset
            ),
        )

    return recipe


def _three_categories(context: PartyContext) -> list:
    """The party has its category and two more; their IDs in order."""
    for number in (2, 3):
        tournament_category_service.create_tournament_category(
            context.party.id, f'Category {number} {context.token}'
        ).unwrap()
    ids = _category_ids(context)
    assert len(ids) == 3
    return ids


def _categories(context: PartyContext) -> list:
    service = tournament_category_service
    return service.get_tournament_categories_for_party(context.party.id)


def _category_ids(context: PartyContext) -> list:
    return [category.id for category in _categories(context)]


def _category_title(category_id) -> str | None:
    category = tournament_category_service.find_tournament_category(category_id)
    return category.title if category is not None else None


# --- coins ----------------------------------------------------------------------


def _coins_update(context: PartyContext, variant: str) -> PartyAction:
    def saved(response, changed) -> bool:
        settings = coin_service.get_coin_settings(context.party.id)
        return settings.enabled and settings.default_coin_amount == 7

    return PartyAction(
        call=_post(
            '/for_party/<party_id>/coins',
            {'enabled': 'y', 'default_coin_amount': '7'},
            party_id=context.party.id,
        ),
        effect=saved,
    )


def _coins_adjust(context: PartyContext, variant: str) -> PartyAction:
    user = context.env.cast.players['newcomer']
    known = variant == 'known user'
    screen_name = user.screen_name if known else 'Nobody' + context.token

    def booked(response, changed) -> bool:
        entries = coin_service.get_recent_coin_ledger_entries_for_user(
            context.party.id, user.id
        )
        return any(
            entry.kind == CoinLedgerEntryKind.admin_adjustment
            for entry in entries
        )

    return PartyAction(
        call=_post(
            '/for_party/<party_id>/coins/adjust',
            {'screen_name': screen_name, 'plus_amount': '5', 'note': 'Bonus'},
            party_id=context.party.id,
        ),
        effect=booked,
    )


# --- rule templates ---------------------------------------------------------------


def _rule_template_data(slug: str, token: str) -> dict:
    return {
        'slug': slug,
        'title': 'Rules ' + token,
        'body_format': 'markdown',
        'body': 'Rule body ' + token,
    }


def _rule_template_create(context: PartyContext, variant: str) -> PartyAction:
    slug = 'new-rules-' + context.token
    service = tournament_rule_template_service
    return PartyAction(
        call=_post(
            '/for_party/<party_id>/rules',
            _rule_template_data(slug, context.token),
            party_id=context.party.id,
        ),
        effect=lambda response, changed: (
            service.find_tournament_rule_template_by_slug_for_party(
                context.party.id, slug
            )
            is not None
        ),
    )


def _rule_template_update(context: PartyContext, variant: str) -> PartyAction:
    if variant == USED_BY_A_TOURNAMENT:
        return _used_rule_template_update(context)
    template_id = context.objects['rule_template_id']
    template = tournament_rule_template_service.find_tournament_rule_template(
        template_id
    )
    data = _rule_template_data(template.slug, 'changed-' + context.token)
    return PartyAction(
        call=_post(
            '/rules/<uuid:rule_template_id>', data, rule_template_id=template_id
        ),
        effect=lambda response, changed: (
            tournament_rule_template_service.find_tournament_rule_template(
                template_id
            ).body
            == data['body']
        ),
    )


def _used_rule_template_update(context: PartyContext) -> PartyAction:
    """In the party of the site: the rules page of the tournament that
    uses the template shows the new text."""
    party = context.env.site_party
    slug = 'site-rules-' + context.token
    template = tournament_rule_template_service.create_tournament_rule_template(
        party.id, slug, 'Rules', RuleTemplateBodyFormat.markdown, 'Old rules ' + context.token
    ).unwrap()  # fmt: skip
    tournament = _tournament(context, party, rules_page_slug=slug)
    data = _rule_template_data(slug, 'changed-' + context.token)

    def shown(response, changed) -> bool:
        site = context.env.apps['site']
        with http_client(site) as client:
            page = client.get(
                f'{BASE_URLS["site"]}/tournaments/{tournament.slug}/rules'
            )
        return page.status_code == 200 and data['body'] in page.get_data(
            as_text=True
        )

    return PartyAction(
        call=_post(
            '/rules/<uuid:rule_template_id>', data, rule_template_id=template.id
        ),
        effect=shown,
        tournament_ids={tournament.id},
    )


# --- logos ----------------------------------------------------------------------


def _png() -> BytesIO:
    buffer = BytesIO()
    Image.new('RGB', (8, 8)).save(buffer, 'PNG')
    buffer.seek(0)
    return buffer


# kind → (find an asset, get all assets)
LOGO_SERVICES = {
    'tournament': (
        logo_service.find_tournament_logo_asset,
        logo_service.get_tournament_logo_assets,
    ),
    'sponsor': (
        logo_service.find_sponsor_logo_asset,
        logo_service.get_sponsor_logo_assets,
    ),
}


def _find_logo(kind: str, asset_id):
    return LOGO_SERVICES[kind][0](asset_id)


def _logo_labels(kind: str) -> list[str]:
    return [asset.label for asset in LOGO_SERVICES[kind][1]()]


def _logo_upload(context: PartyContext, kind: str, variant: str):
    label = 'Uploaded ' + context.token
    return PartyAction(
        call=_post(
            f'/for_party/<party_id>/logos/{kind}/upload',
            {'file': (_png(), 'logo.png'), 'label': label},
            party_id=context.party.id,
        ),
        effect=lambda response, changed: label in _logo_labels(kind),
    )


def _logo_update(context: PartyContext, kind: str, variant: str):
    asset_id = context.objects[f'{kind}_logo_asset_id']
    label = 'Renamed ' + context.token
    data = {'label': label}
    if kind == 'sponsor':
        data['target_url'] = 'https://example.org/' + context.token

    def changed_label(response, changed) -> bool:
        asset = _find_logo(kind, asset_id)
        target = data.get('target_url')
        return asset.label == label and (
            target is None or asset.target_url == target
        )

    return PartyAction(
        call=_post(f'/logos/{kind}/{asset_id}', data),
        effect=changed_label,
    )


def _logo_delete(context: PartyContext, kind: str, variant: str):
    asset_id = context.objects[f'{kind}_logo_asset_id']
    ids = set()
    if variant == USED_BY_A_TOURNAMENT:
        url_path = _find_logo(kind, asset_id).url_path
        fields = (
            {'logo_url': url_path}
            if kind == 'tournament'
            else {'is_sponsored': True, 'sponsor_logo_url': url_path}
        )
        ids = {_tournament(context, **fields).id}
    return PartyAction(
        call=_post(f'/logos/{kind}/{asset_id}/delete'),
        effect=lambda response, changed: _find_logo(kind, asset_id) is None,
        tournament_ids=ids,
    )


LOGO_RECIPES = {
    'upload': _logo_upload,
    'update': _logo_update,
    'delete': _logo_delete,
}


RECIPES = {
    'category_create': _category_create,
    'category_update': _category_update,
    'category_move_up': _category_move('up'),
    'category_move_down': _category_move('down'),
    'coins_update': _coins_update,
    'coins_adjust': _coins_adjust,
    'rule_template_create': _rule_template_create,
    'rule_template_update': _rule_template_update,
}
