"""
byceps.services.tournament.tournament_rule_template_service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Rule templates that tournaments link to by slug.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import datetime

from flask_babel import gettext
from sqlalchemy import select

from byceps.database import db
from byceps.services.party.dbmodels import DbParty
from byceps.services.party.models import PartyID
from byceps.util.result import Err, Ok, Result
from byceps.util.uuid import generate_uuid7

from .dbmodels import (
    DbTournamentRuleTemplate,
)
from .models import (
    RuleTemplateBodyFormat,
    TournamentRuleTemplate,
    TournamentRuleTemplateID,
)
from .rule_template_links import change_rule_template_slug
from .service_helpers import (
    db_tournament_rule_template_to_model,
)
from .unique_commit import commit_unless_taken


def create_tournament_rule_template(
    party_id: PartyID,
    slug: str,
    title: str,
    body_format: RuleTemplateBodyFormat,
    body: str,
) -> Result[TournamentRuleTemplate, str]:
    normalize_result = _normalize_rule_template_input(slug, title, body)
    if normalize_result.is_err():
        return Err(normalize_result.unwrap_err())
    normalized_slug, normalized_title, normalized_body = (
        normalize_result.unwrap()
    )

    db_party = db.session.get(DbParty, party_id)
    if db_party is None:
        return Err(gettext('Unknown party.'))

    if _is_slug_taken(party_id, normalized_slug):
        return Err(_slug_taken_message())

    now = datetime.utcnow()
    db_rule_template = DbTournamentRuleTemplate(
        TournamentRuleTemplateID(generate_uuid7()),
        party_id,
        normalized_slug,
        normalized_title,
        body_format,
        normalized_body,
        now,
    )
    db.session.add(db_rule_template)
    commit_result = commit_unless_taken(
        lambda: _is_slug_taken(party_id, normalized_slug),
        _slug_taken_message,
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())

    return Ok(db_tournament_rule_template_to_model(db_rule_template))


def _normalize_rule_template_input(
    slug: str, title: str, body: str
) -> Result[tuple[str, str, str], str]:
    normalized_slug = slug.strip()
    normalized_title = title.strip()
    normalized_body = body.strip()

    if not normalized_slug:
        return Err(gettext('Please enter a slug for the rule template.'))
    if not normalized_title:
        return Err(gettext('Please enter a title for the rule template.'))
    if not normalized_body:
        return Err(gettext('Please enter a text for the rule template.'))

    return Ok((normalized_slug, normalized_title, normalized_body))


def update_tournament_rule_template(
    rule_template_id: TournamentRuleTemplateID,
    slug: str,
    title: str,
    body_format: RuleTemplateBodyFormat,
    body: str,
) -> Result[TournamentRuleTemplate, str]:
    db_rule_template = _find_db_tournament_rule_template(rule_template_id)
    if db_rule_template is None:
        return Err(gettext('Unknown rule template.'))

    normalize_result = _normalize_rule_template_input(slug, title, body)
    if normalize_result.is_err():
        return Err(normalize_result.unwrap_err())
    normalized_slug, normalized_title, normalized_body = (
        normalize_result.unwrap()
    )

    party_id = db_rule_template.party_id
    if _is_slug_taken(party_id, normalized_slug, except_id=rule_template_id):
        return Err(_slug_taken_message())

    change_rule_template_slug(db_rule_template, normalized_slug)
    db_rule_template.title = normalized_title
    db_rule_template.body_format = body_format.value
    db_rule_template.body = normalized_body
    db_rule_template.updated_at = datetime.utcnow()

    commit_result = commit_unless_taken(
        lambda: _is_slug_taken(
            party_id, normalized_slug, except_id=rule_template_id
        ),
        _slug_taken_message,
    )
    if commit_result.is_err():
        return Err(commit_result.unwrap_err())

    return Ok(db_tournament_rule_template_to_model(db_rule_template))


def _is_slug_taken(
    party_id: PartyID,
    slug: str,
    *,
    except_id: TournamentRuleTemplateID | None = None,
) -> bool:
    db_rule_template = db.session.scalar(
        select(DbTournamentRuleTemplate).filter_by(party_id=party_id, slug=slug)
    )
    return db_rule_template is not None and db_rule_template.id != except_id


def _slug_taken_message() -> str:
    return gettext('This slug is already used by another rule template.')


def find_tournament_rule_template(
    rule_template_id: TournamentRuleTemplateID,
) -> TournamentRuleTemplate | None:
    db_rule_template = _find_db_tournament_rule_template(rule_template_id)
    if db_rule_template is None:
        return None

    return db_tournament_rule_template_to_model(db_rule_template)


def find_tournament_rule_template_by_slug_for_party(
    party_id: PartyID,
    slug: str,
) -> TournamentRuleTemplate | None:
    db_rule_template = db.session.scalar(
        select(DbTournamentRuleTemplate).filter_by(
            party_id=party_id,
            slug=slug,
        )
    )
    if db_rule_template is None:
        return None

    return db_tournament_rule_template_to_model(db_rule_template)


def get_tournament_rule_templates_for_party(
    party_id: PartyID,
) -> list[TournamentRuleTemplate]:
    db_rule_templates = db.session.scalars(
        select(DbTournamentRuleTemplate)
        .filter_by(party_id=party_id)
        .order_by(
            DbTournamentRuleTemplate.title.asc(),
            DbTournamentRuleTemplate.slug.asc(),
        )
    ).all()

    return [
        db_tournament_rule_template_to_model(item) for item in db_rule_templates
    ]


def _find_db_tournament_rule_template(
    rule_template_id: TournamentRuleTemplateID,
) -> DbTournamentRuleTemplate | None:
    return db.session.get(DbTournamentRuleTemplate, rule_template_id)
