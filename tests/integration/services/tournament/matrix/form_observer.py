"""
Watch which forms a request validates: the errors per field after
`validate()`, and which rule rejected which field. Independent of the
evidence recorder (which only collects the same facts for proof N10),
so a test can check its own request.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
import secrets
import string

from wtforms import Field, Form
from wtforms.validators import StopValidation, ValidationError

from .evidence_recorder import rule_name
from .form_cases import Filler


TEXT_ALPHABET = string.ascii_lowercase + string.digits


@dataclass
class FormObservation:
    # form class name → field → error messages, per `validate()` call
    validated: list[tuple[str, dict[str, list[str]]]] = field(
        default_factory=list
    )
    rejections: set[tuple[str, str, str]] = field(default_factory=set)

    def errors_of(self, form_class_name: str) -> dict[str, list[str]] | None:
        """The field errors of the last validation of the form class."""
        for name, errors in reversed(self.validated):
            if name == form_class_name:
                return errors
        return None

    def rejected(self, form_class_name: str, field_name: str, rule: str):
        return (form_class_name, field_name, rule) in self.rejections


@contextmanager
def observed_forms() -> Iterator[FormObservation]:
    observation = FormObservation()
    original_validate = Form.validate
    original_chain = Field._run_validation_chain

    def validate(self, *args, **kwargs):
        result = original_validate(self, *args, **kwargs)
        observation.validated.append(
            (
                type(self).__name__,
                {name: list(f.errors) for name, f in self._fields.items()},
            )
        )
        return result

    def run_validation_chain(self, form, validators):
        watched = [_watched(observation, v) for v in validators]
        return original_chain(self, form, watched)

    Form.validate = validate
    Field._run_validation_chain = run_validation_chain
    try:
        yield observation
    finally:
        Form.validate = original_validate
        Field._run_validation_chain = original_chain


def _watched(observation: FormObservation, validator):
    def check(form, field) -> None:
        try:
            validator(form, field)
        except StopValidation as error:
            if error.args and error.args[0]:
                _note(observation, form, field, validator)
            raise
        except ValidationError:
            _note(observation, form, field, validator)
            raise

    # Keep the rule's name for the evidence recorder, which wraps the
    # chain, too.
    check.__name__ = rule_name(validator)
    return check


def _note(observation, form, field, validator) -> None:
    observation.rejections.add(
        (type(form).__name__, field.short_name, rule_name(validator))
    )


# --- values -------------------------------------------------------------------


def resolve(values: dict) -> dict:
    """Turn `Filler` placeholders into texts of their length."""
    return {key: _resolve(value) for key, value in values.items()}


def _resolve(value):
    if isinstance(value, Filler):
        return filler_text(value.length)
    return value


def filler_text(length: int) -> str:
    """A fresh lowercase text of the length (letters and digits only,
    so it also passes a slug pattern)."""
    return ''.join(secrets.choice(TEXT_ALPHABET) for _ in range(length))
