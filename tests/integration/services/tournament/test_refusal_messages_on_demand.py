"""
Services build a refusal message only when they refuse.

Inside a request whose locales have not been negotiated (the hook that
sets them did not run, as in a test request context), translating
fails. A call that succeeds must not translate a message it does not
return.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from contextlib import contextmanager

from flask import g

from byceps.services.tournament import (
    tournament_category_service,
    tournament_prize_service,
    tournament_rule_template_service,
    tournament_service,
)
from byceps.services.tournament.models import (
    RegistrationMode,
    RuleTemplateBodyFormat,
    TournamentMode,
)
from byceps.services.tournament.tourney_tournament_fields import (
    TournamentFieldValues,
)

from tests.helpers import generate_token


@contextmanager
def _request_without_locales(app):
    # A fresh application context, so no earlier request of the same
    # context has negotiated locales.
    with app.app_context(), app.test_request_context():
        assert 'locales' not in g
        yield


def test_categories_succeed_without_translating(admin_app, isolated_party):
    party_id = isolated_party.id

    with _request_without_locales(admin_app):
        first = tournament_category_service.create_tournament_category(
            party_id, 'Main'
        ).unwrap()
        tournament_category_service.create_tournament_category(
            party_id, 'Side'
        ).unwrap()
        tournament_category_service.update_tournament_category(
            first.id, 'Main Event'
        ).unwrap()
        tournament_category_service.move_tournament_category_down(
            first.id
        ).unwrap()
        tournament_category_service.move_tournament_category_up(
            first.id
        ).unwrap()


def test_rule_templates_succeed_without_translating(admin_app, isolated_party):
    party_id = isolated_party.id

    with _request_without_locales(admin_app):
        template = (
            tournament_rule_template_service.create_tournament_rule_template(
                party_id,
                'rules',
                'Rules',
                RuleTemplateBodyFormat.markdown,
                'Play fair.',
            ).unwrap()
        )
        tournament_rule_template_service.update_tournament_rule_template(
            template.id,
            'rules-2',
            'Rules',
            RuleTemplateBodyFormat.markdown,
            'Play fair.',
        ).unwrap()


def test_tournaments_and_prizes_succeed_without_translating(
    admin_app, isolated_party, admin_user
):
    party_id = isolated_party.id

    with _request_without_locales(admin_app):
        # With a category of its own: the default category of a party
        # gets a translated title, which is no refusal message.
        category = tournament_category_service.create_tournament_category(
            party_id, 'Main'
        ).unwrap()
        tournament = tournament_service.create_tournament(
            party_id,
            'tournament-' + generate_token().lower(),
            admin_user,
            TournamentFieldValues(
                title='Cup',
                mode=TournamentMode.duel,
                registration_mode=RegistrationMode.solo,
            ),
            category_id=category.id,
        ).unwrap()
        prize = tournament_prize_service.create_tournament_prize(
            tournament.id, 1, RuleTemplateBodyFormat.markdown, 'A cup'
        ).unwrap()
        tournament_prize_service.update_tournament_prize(
            prize.id, 2, RuleTemplateBodyFormat.markdown, 'A cup'
        ).unwrap()
