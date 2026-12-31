"""
A stage type can be switched off: it is then neither offered nor
accepted for a tournament.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from dataclasses import replace
from types import SimpleNamespace

from flask_babel import gettext

from byceps.services.tournament import stage_form_choices, stage_service
from byceps.services.tournament.models import (
    RegistrationMode,
    StageType,
    TournamentMode,
)


MODE = TournamentMode.duel
REGISTRATION_MODE = RegistrationMode.solo


def _offered_types() -> list[str]:
    choices = stage_form_choices.build_stage_form_type_choices(
        MODE, REGISTRATION_MODE.value
    )
    return [value for value, _ in choices]


def _disable(monkeypatch, type_value: str) -> None:
    specs = [
        replace(spec, enabled=spec.type.value != type_value)
        for spec in stage_service.get_available_stage_type_specs()
    ]
    specs_by_type = {spec.type: spec for spec in specs}
    monkeypatch.setattr(
        stage_form_choices, 'get_available_stage_type_specs', lambda: specs
    )
    monkeypatch.setattr(
        stage_service, 'get_stage_type_spec', specs_by_type.__getitem__
    )


def test_disabled_stage_type_is_not_offered(app, monkeypatch):
    with app.test_request_context():
        offered = _offered_types()
        _disable(monkeypatch, offered[0])

        assert _offered_types() == offered[1:]


def test_disabled_stage_type_is_refused(app, monkeypatch):
    tournament = SimpleNamespace(
        mode=MODE.value, registration_mode=REGISTRATION_MODE.value
    )
    with app.test_request_context():
        type_value = _offered_types()[0]
        stage_type = StageType(type_value)
        check = stage_service._check_stage_type_allowed_for_tournament
        assert check(tournament, stage_type) is None

        _disable(monkeypatch, type_value)

        assert check(tournament, stage_type) == gettext(
            'This stage type is currently disabled.'
        )
