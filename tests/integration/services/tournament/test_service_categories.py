"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from byceps.services.tournament import (
    tournament_category_service,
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


def _category_titles(party_id) -> list[str]:
    categories = (
        tournament_category_service.get_tournament_categories_for_party(
            party_id
        )
    )
    return [category.title for category in categories]


def test_tournament_categories_can_be_created_and_reordered(
    admin_app, isolated_party
):
    party = isolated_party
    create_main_result = tournament_category_service.create_tournament_category(
        party.id, 'Hauptturnier'
    )
    assert create_main_result.is_ok()
    main_category = create_main_result.unwrap()

    create_side_result = tournament_category_service.create_tournament_category(
        party.id, 'Nebenturnier'
    )
    assert create_side_result.is_ok()
    side_category = create_side_result.unwrap()

    assert _category_titles(party.id) == [
        'Hauptturnier',
        'Nebenturnier',
    ]

    move_up_result = tournament_category_service.move_tournament_category_up(
        main_category.id
    )
    assert move_up_result.is_err()

    move_down_result = (
        tournament_category_service.move_tournament_category_down(
            main_category.id
        )
    )
    assert move_down_result.is_ok()

    assert _category_titles(party.id) == [
        'Nebenturnier',
        'Hauptturnier',
    ]

    move_down_result = (
        tournament_category_service.move_tournament_category_down(
            side_category.id
        )
    )
    assert move_down_result.is_ok()

    assert _category_titles(party.id) == [
        'Hauptturnier',
        'Nebenturnier',
    ]


def test_tournament_rule_templates_can_be_created_and_updated(admin_app, party):
    create_result = (
        tournament_rule_template_service.create_tournament_rule_template(
            party.id,
            'pubg-regeln',
            'PubG Regeln',
            RuleTemplateBodyFormat.markdown,
            '# Regeln\n\nKeine Cheats.',
        )
    )
    assert create_result.is_ok()
    created_template = create_result.unwrap()
    assert created_template.slug == 'pubg-regeln'
    assert created_template.body_format == RuleTemplateBodyFormat.markdown

    templates = tournament_rule_template_service.get_tournament_rule_templates_for_party(
        party.id
    )
    assert [template.slug for template in templates] == ['pubg-regeln']

    update_result = (
        tournament_rule_template_service.update_tournament_rule_template(
            created_template.id,
            'pubg-rules',
            'PubG Rules',
            RuleTemplateBodyFormat.html,
            '<h2>Rules</h2><p>No cheats.</p>',
        )
    )
    assert update_result.is_ok()
    updated_template = update_result.unwrap()
    assert updated_template.slug == 'pubg-rules'
    assert updated_template.body_format == RuleTemplateBodyFormat.html

    found_template = tournament_rule_template_service.find_tournament_rule_template_by_slug_for_party(
        party.id, 'pubg-rules'
    )
    assert found_template is not None
    assert found_template.id == created_template.id


def test_tournaments_are_sorted_by_category_position(
    admin_app, isolated_party, admin_user
):
    party = isolated_party
    main_category_result = (
        tournament_category_service.create_tournament_category(
            party.id, 'Hauptturnier'
        )
    )
    assert main_category_result.is_ok()
    main_category = main_category_result.unwrap()

    side_category_result = (
        tournament_category_service.create_tournament_category(
            party.id, 'Nebenturnier'
        )
    )
    assert side_category_result.is_ok()
    side_category = side_category_result.unwrap()

    side_tourney_result = tournament_service.create_tournament(
        party.id,
        'tournament-side-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='Side Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
        category_id=side_category.id,
    )
    assert side_tourney_result.is_ok()

    main_tourney_result = tournament_service.create_tournament(
        party.id,
        'tournament-main-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='Main Cup',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
        ),
        category_id=main_category.id,
    )
    assert main_tourney_result.is_ok()

    tournaments = tournament_service.get_tournaments_for_party(party.id)
    assert [tournament.title for tournament in tournaments] == [
        'Main Cup',
        'Side Cup',
    ]


def test_changing_a_rule_template_slug_keeps_tournaments_linked(
    admin_app, isolated_party, admin_user
):
    party = isolated_party
    template = tournament_rule_template_service.create_tournament_rule_template(
        party.id, 'rules-old', 'Regeln', RuleTemplateBodyFormat.markdown, 'Fair'
    ).unwrap()
    tournament = tournament_service.create_tournament(
        party.id,
        'tournament-rules-' + generate_token().lower(),
        admin_user,
        TournamentFieldValues(
            title='NS Rules',
            mode=TournamentMode.duel,
            registration_mode=RegistrationMode.solo,
            rules_page_slug='rules-old',
        ),
    ).unwrap()

    assert tournament_rule_template_service.update_tournament_rule_template(
        template.id,
        'rules-new',
        'Regeln',
        RuleTemplateBodyFormat.markdown,
        'Fair',
    ).is_ok()

    reloaded = tournament_service.find_tournament_for_party(
        party.id, tournament.id
    )
    assert reloaded.rules_page_slug == 'rules-new'
