"""
byceps.services.tournament.blueprints.admin.routes_create
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The page to create a tournament: one form; the tournament exists right
after it was sent, with the stages of the chosen format (stage template)
in their default setup.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g, request
from flask_babel import gettext

from byceps.services.tournament import (
    stage_structure_service,
    tournament_service,
)
from byceps.services.tournament.forms import TournamentCreateForm
from byceps.services.tournament.models import Tournament
from byceps.util.framework.flash import flash_error, flash_success
from byceps.util.framework.templating import templated
from byceps.util.views import permission_required, redirect_to

from . import routes_copy
from .result_helpers import get_party_or_404
from .structure_templates import (
    find_offered_template,
    get_offered_templates,
)
from .tournament_creation import (
    build_created_field_values,
    build_unique_slug,
    get_create_form_data,
    is_slug_taken,
)
from .tournament_form_helpers import (
    assert_party_has_categories_or_redirect,
    parse_category_id,
    set_category_choices_for_form,
)


def register(blueprint):
    routes_copy.register(blueprint)

    @blueprint.get('/for_party/<party_id>/create')
    @permission_required('tournament.manage')
    @templated('admin/tournament/create_form')
    def create_form(party_id, erroneous_form=None):
        party = get_party_or_404(party_id)
        redirect_response = assert_party_has_categories_or_redirect(party)
        if redirect_response is not None:
            return redirect_response

        form = erroneous_form or TournamentCreateForm(
            data=get_create_form_data(party)
        )
        _set_choices(form, party.id)
        return {
            'party': party,
            'form': form,
            'structure_templates': get_offered_templates(None),
            'copyable_tournaments': routes_copy.get_copyable_tournaments(
                party.id
            ),
        }

    @blueprint.post('/for_party/<party_id>/create')
    @permission_required('tournament.manage')
    def create(party_id):
        party = get_party_or_404(party_id)
        redirect_response = assert_party_has_categories_or_redirect(party)
        if redirect_response is not None:
            return redirect_response

        form = TournamentCreateForm(request.form)
        _set_choices(form, party.id)
        tournament = _create_tournament(party.id, form)
        if tournament is None:
            return create_form(party.id, form)

        flash_success(
            gettext(
                'Tournament "%(title)s" has been created.',
                title=tournament.title,
            )
        )
        return _create_structure(tournament, form.structure_template.data)


def _set_choices(form, party_id) -> None:
    set_category_choices_for_form(form, party_id)
    form.set_structure_template_choices(
        [
            (template.key, template.label())
            for template in get_offered_templates(None)
        ]
    )


def _create_structure(tournament: Tournament, template_key: str):
    """Create the stages with the template's defaults; if that is not
    possible (e.g. a format that needs values first), the template can
    be chosen again in the tab "Structure"."""
    template = find_offered_template(None, template_key)
    result = stage_structure_service.create_structure(
        tournament,
        template,
        template.default_values(tournament.participant_limit),
        g.user.as_user(),
    )
    if result.is_ok():
        return redirect_to(
            '.view', party_id=tournament.party_id, tournament_id=tournament.id
        )

    flash_error(
        gettext(
            'The structure could not be created yet: %(reason)s',
            reason=result.unwrap_err(),
        )
    )
    return redirect_to(
        '.view',
        party_id=tournament.party_id,
        tournament_id=tournament.id,
        tab='stages',
        template=template.key,
    )


def _create_tournament(party_id, form) -> Tournament | None:
    """Create the tournament from the form; return `None` (with the
    errors on the form or flashed) if that is not possible."""
    if not form.validate():
        return None

    template = find_offered_template(None, form.structure_template.data)

    slug = _get_slug(party_id, form)
    if slug is None:
        return None

    result = tournament_service.create_tournament(
        party_id,
        slug,
        g.user.as_user(),
        build_created_field_values(form, template.mode),
        category_id=parse_category_id(form.category_id.data),
    )
    if result.is_err():
        flash_error(result.unwrap_err())
        return None

    return result.unwrap()


def _get_slug(party_id, form) -> str | None:
    """Return the entered slug or one built from the title; add the
    error to the form if there is none."""
    slug = (form.slug.data or '').strip()
    if slug:
        return slug

    slug = build_unique_slug(
        form.title.data, lambda value: is_slug_taken(party_id, value)
    )
    if slug is None:
        form.title.errors.append(
            gettext('The title needs letters or digits for the address.')
        )
    return slug
