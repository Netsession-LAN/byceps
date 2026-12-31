"""
What the form classes of the inventory say when imported: the
validation rules of every field (completeness proof N10) and the
number range of every numeric field (proof N9).

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from importlib import import_module

from wtforms.validators import NumberRange


# Rules that never reject a value on their own (they only stop the
# chain for empty input).
NON_REJECTING_RULES = frozenset({'Optional'})
NUMBER_FIELD_CLASSES = frozenset({'IntegerField', 'DecimalField'})


def form_class(name: str) -> type:
    """`path:Class` of the inventory → the class."""
    path, class_name = name.split(':')
    module = import_module(path.removesuffix('.py').replace('/', '.'))
    return getattr(module, class_name)


def field_rules(name: str, field_name: str) -> list[str]:
    """Every rule that can reject a value of the field: its validators
    and an inline `validate_<field>` method of the form."""
    cls = form_class(name)
    unbound = getattr(cls, field_name, None)
    validators = (unbound.kwargs.get('validators') if unbound else None) or []
    rules = [_rule_name(v) for v in validators]
    if callable(getattr(cls, f'validate_{field_name}', None)):
        rules.append(f'validate_{field_name}')
    return [rule for rule in rules if rule not in NON_REJECTING_RULES]


def _rule_name(validator) -> str:
    name = getattr(validator, '__name__', None)
    return name if isinstance(name, str) else type(validator).__name__


def number_ranges(forms: dict) -> dict[str, set[tuple[int, int]]]:
    """Field name → the (lowest, highest) value the forms accept, for
    every numeric field with a known range."""
    ranges: dict[str, set[tuple[int, int]]] = {}
    for name, fields in forms.items():
        cls = form_class(name)
        for field_name in fields:
            for bounds in _ranges_of(getattr(cls, field_name, None)):
                ranges.setdefault(field_name, set()).add(bounds)
    return ranges


def _ranges_of(unbound) -> Iterator[tuple[int, int]]:
    if unbound is None:
        return
    validators = unbound.kwargs.get('validators') or []
    if unbound.field_class.__name__ in NUMBER_FIELD_CLASSES:
        for validator in validators:
            if isinstance(validator, NumberRange):
                yield validator.min, validator.max
    numbers = _integer_choices(unbound.kwargs.get('choices'))
    if numbers:
        yield min(numbers), max(numbers)


def _integer_choices(choices) -> list[int]:
    if not isinstance(choices, list | tuple):
        return []
    values = [
        choice[0] if isinstance(choice, list | tuple) else choice
        for choice in choices
    ]
    values = [str(value) for value in values if str(value) != '']
    if not values or not all(value.lstrip('-').isdigit() for value in values):
        return []
    return [int(value) for value in values]


def boundary_values(bounds: tuple[int | None, int | None]) -> list[int]:
    """One value below, at and above each known bound."""
    values = []
    for bound in bounds:
        if bound is not None:
            values += [bound - 1, bound, bound + 1]
    return sorted(set(values))
