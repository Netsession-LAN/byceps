"""
:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from flask import get_flashed_messages, request
import pytest
from wtforms import StringField
from wtforms.validators import InputRequired

from byceps.services.authn.password.blueprints.common.forms import (
    RequestResetForm,
    ResetForm,
    UpdateForm,
)
from byceps.services.user.creation.blueprints.site.forms import UserCreateForm
from byceps.services.user.email_address.blueprints.site.forms import (
    RequestConfirmationEmailForm,
)
from byceps.util import turnstile


class ExampleForm(turnstile.TurnstileProtectedForm):
    turnstile_action = 'example'

    name = StringField('Name', [InputRequired()])


class UnprotectedExampleForm(ExampleForm):
    turnstile_action = None


@pytest.fixture(autouse=True)
def locale(app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOCALE', 'en')
    monkeypatch.setattr(app, 'secret_key', 'test-secret-key')  # nosec B105 - fake test credentials


@pytest.fixture
def verified_actions(monkeypatch):
    """Record the verified actions; the result is set per test."""
    calls: list[str] = []
    result = {'value': True}

    def verify_request(action):
        calls.append(action)
        return result['value']

    monkeypatch.setattr(turnstile, 'verify_request', verify_request)
    return calls, result


def validate(app, form_class, data):
    with app.test_request_context(method='POST', data=data):
        form = form_class(request.form)
        is_valid = form.validate()
        return is_valid, [
            (message.category, message.text)
            for message in get_flashed_messages()
        ]


def test_passes_with_verified_token(app, verified_actions):
    calls, _ = verified_actions

    is_valid, flashed = validate(app, ExampleForm, {'name': 'x'})

    assert is_valid
    assert calls == ['example']
    assert flashed == []


def test_fails_with_unverified_token(app, verified_actions):
    calls, result = verified_actions
    result['value'] = False

    is_valid, flashed = validate(app, ExampleForm, {'name': 'x'})

    assert not is_valid
    assert calls == ['example']
    assert flashed == [
        ('danger', 'Turnstile verification failed. Please try again.')
    ]


def test_invalid_fields_skip_verification(app, verified_actions):
    calls, _ = verified_actions

    is_valid, _ = validate(app, ExampleForm, {})

    assert not is_valid
    assert calls == []


def test_without_action_skips_verification(app, verified_actions):
    calls, result = verified_actions
    result['value'] = False

    is_valid, _ = validate(app, UnprotectedExampleForm, {'name': 'x'})

    assert is_valid
    assert calls == []


@pytest.mark.parametrize(
    ('form_class', 'expected_action'),
    [
        (RequestResetForm, 'password_reset_request'),
        (ResetForm, 'password_reset'),
        (UpdateForm, None),
        (UserCreateForm, 'user_create'),
        (RequestConfirmationEmailForm, 'email_confirmation_request'),
    ],
)
def test_form_actions(form_class, expected_action):
    assert form_class.turnstile_action == expected_action
