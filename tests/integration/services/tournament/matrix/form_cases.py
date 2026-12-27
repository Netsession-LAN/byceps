"""
The cases of completeness proof N10, generated from the field
definitions of the form classes: for every form one valid submission;
for every validation rule of every field the values just outside the
rule (rejected) and, where the rule has bounds, the values at the
bounds (accepted).

Values come from the validator objects (`Length`, `NumberRange`,
`Regexp`, `InputRequired`). Rules that relate a field to other fields
(a function or an inline `validate_<field>` method) cannot be derived
from one field; their counter-examples stand in `RELATIONAL_RULES`,
keyed by the rule, not by the form. A rule without a derivation fails
`test_every_rule_has_cases`, so a new kind of rule cannot slip
through.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    Regexp,
)

from .completeness_forms import field_rules, form_class


NOT_A_SLUG_CANDIDATES = ('Not A Slug!', 'UPPER', 'a b', '_', '!')
START = '2027-03-01T18:00'
START_PLUS_MINUTE = '2027-03-01T18:01'
START_MINUS_MINUTE = '2027-03-01T17:59'

# rule → (rejected field values, accepted field values at the bound)
RELATIONAL_RULES: dict[str, tuple[list[dict], list[dict]]] = {
    'validate_registration_deadline_order': (
        [{'starts_at': START, 'registration_deadline': START_PLUS_MINUTE}],
        [{'starts_at': START, 'registration_deadline': START}],
    ),
    'validate_roster_lock_order': (
        [
            {
                'starts_at': START,
                'registration_deadline': START,
                'roster_lock_at': START_MINUS_MINUTE,
            },
            {'starts_at': START, 'roster_lock_at': START_PLUS_MINUTE},
        ],
        [
            {
                'starts_at': START,
                'registration_deadline': START,
                'roster_lock_at': START,
            }
        ],
    ),
    'validate_checkin_order': (
        [
            {
                'starts_at': START,
                'checkin_open_at': START_MINUS_MINUTE,
                'checkin_close_at': START_MINUS_MINUTE,
            },
            {
                'starts_at': START,
                'checkin_open_at': START_MINUS_MINUTE,
                'checkin_close_at': START_PLUS_MINUTE,
            },
        ],
        [
            {
                'starts_at': START,
                'checkin_open_at': START_MINUS_MINUTE,
                'checkin_close_at': START,
            }
        ],
    ),
    # The check-in section checks the order only with check-in in use;
    # the start is the stored one (`form_routes`: START).
    'validate_checkin_close_at': (
        [
            {
                'use_checkin': 'y',
                'checkin_open_at': START_MINUS_MINUTE,
                'checkin_close_at': START_MINUS_MINUTE,
            },
            {
                'use_checkin': 'y',
                'checkin_open_at': START_MINUS_MINUTE,
                'checkin_close_at': START_PLUS_MINUTE,
            },
        ],
        [
            {
                'use_checkin': 'y',
                'checkin_open_at': START_MINUS_MINUTE,
                'checkin_close_at': START,
            }
        ],
    ),
    # The stored registration deadline and roster lock are START
    # (`form_routes`); the start must not lie before them.
    'validate_start_after_stored_times': (
        [{'starts_at': START_MINUS_MINUTE}],
        [{'starts_at': START}],
    ),
    # FlatOut 2 races take 6 to 8 players; the rule does not apply to
    # other types (the stage form of the matrix is a duel tournament's).
    'validate_flatout2_heat_size': (
        [
            {
                'type': 'ffa_flatout2_single_elimination',
                'max_players_per_match': '5',
            },
            {
                'type': 'ffa_flatout2_single_elimination',
                'max_players_per_match': '9',
            },
        ],
        [{'type': 'single_elimination', 'max_players_per_match': '5'}],
    ),
    'validate_coin_name_singular': (
        [{'coin_name_singular': 'Coin', 'coin_name_plural': ''}],
        [{'coin_name_singular': 'Coin', 'coin_name_plural': 'Coins'}],
    ),
    'validate_coin_name_plural': (
        [{'coin_name_singular': '', 'coin_name_plural': 'Coins'}],
        [{'coin_name_singular': 'Coin', 'coin_name_plural': 'Coins'}],
    ),
}
NON_REJECTING = (Optional,)


@dataclass(frozen=True)
class Filler:
    """A text of the given length, different in every submission (so
    that values at a bound do not collide with stored ones)."""

    length: int

    def __str__(self) -> str:
        return f'<{self.length} chars>'


class NoDerivation(Exception):
    """A rule whose violating value cannot be generated."""


@dataclass(frozen=True, kw_only=True)
class FormCase:
    form: str  # `path:Class` as in the inventory
    field: str | None  # `None`: the valid submission of the whole form
    rule: str | None  # `None`: a valid case
    values: dict = field(default_factory=dict)  # overrides of the baseline
    note: str = ''

    @property
    def valid(self) -> bool:
        return self.rule is None

    @property
    def form_class_name(self) -> str:
        return self.form.split(':')[1]

    @property
    def id(self) -> str:
        parts = [self.form_class_name, self.field or '*']
        parts.append(self.rule or 'valid')
        if self.note:
            parts.append(self.note)
        return '.'.join(parts)


def form_cases(forms: dict) -> list[FormCase]:
    """All cases for the forms of the inventory (`path:Class` → fields)."""
    cases = []
    for name in sorted(forms):
        cases.append(FormCase(form=name, field=None, rule=None))
        for field_name in forms[name]:
            cases.extend(field_cases(name, field_name))
    return cases


def field_cases(name: str, field_name: str) -> Iterator[FormCase]:
    cls = form_class(name)
    unbound = getattr(cls, field_name)
    validators = unbound.kwargs.get('validators') or []
    for validator in validators:
        if isinstance(validator, NON_REJECTING):
            continue
        rule = _rule_name(validator)
        yield from _cases_of(name, field_name, rule, validator)
    inline = f'validate_{field_name}'
    if callable(getattr(cls, inline, None)):
        yield from _relational_cases(name, field_name, inline)


def missing_derivations(forms: dict) -> list[str]:
    """Rules of the inventory for which no rejected case is generated."""
    gaps = []
    for name, fields in sorted(forms.items()):
        for field_name in fields:
            try:
                rules = {
                    case.rule
                    for case in field_cases(name, field_name)
                    if not case.valid
                }
            except NoDerivation as error:
                gaps.append(f'{name}.{field_name}: {error}')
                continue
            gaps += [
                f'{name}.{field_name}: no rejected case for {rule}'
                for rule in field_rules(name, field_name)
                if rule not in rules
            ]
    return gaps


def _rule_name(validator) -> str:
    name = getattr(validator, '__name__', None)
    return name if isinstance(name, str) else type(validator).__name__


def _cases_of(name, field_name, rule, validator) -> Iterator[FormCase]:
    def case(value, *, valid: bool, note: str) -> FormCase:
        return FormCase(
            form=name,
            field=field_name,
            rule=None if valid else rule,
            values={field_name: value},
            note=f'{rule}-{note}' if valid else note,
        )

    if isinstance(validator, InputRequired | DataRequired):
        yield case('', valid=False, note='empty')
    elif isinstance(validator, Length):
        yield from _length_cases(validator, case)
    elif isinstance(validator, NumberRange):
        yield from _number_cases(validator, case)
    elif isinstance(validator, Regexp):
        yield case(_not_matching(validator), valid=False, note='pattern')
        yield case(_matching(validator), valid=True, note='pattern')
    elif rule in RELATIONAL_RULES:
        yield from _relational_cases(name, field_name, rule)
    else:
        raise NoDerivation(f'no derivation for rule {rule}')


def _length_cases(validator: Length, case) -> Iterator[FormCase]:
    low, high = validator.min, validator.max
    if high is not None and high >= 0:
        yield case(Filler(high + 1), valid=False, note='above-max')
        yield case(Filler(high), valid=True, note='at-max')
    if low is not None and low > 1:
        yield case(Filler(low - 1), valid=False, note='below-min')
        yield case(Filler(low), valid=True, note='at-min')


def _number_cases(validator: NumberRange, case) -> Iterator[FormCase]:
    low, high = validator.min, validator.max
    if low is not None:
        yield case(str(low - 1), valid=False, note='below-min')
        yield case(str(low), valid=True, note='at-min')
    if high is not None:
        yield case(str(high + 1), valid=False, note='above-max')
        yield case(str(high), valid=True, note='at-max')


def _not_matching(validator: Regexp) -> str:
    for candidate in NOT_A_SLUG_CANDIDATES:
        if validator.regex.match(candidate) is None:
            return candidate
    raise NoDerivation(f'no value violates {validator.regex.pattern}')


def _matching(validator: Regexp) -> str:
    for candidate in ('abc', 'abc-123', '0'):
        if validator.regex.match(candidate) is not None:
            return candidate
    raise NoDerivation(f'no value matches {validator.regex.pattern}')


def _relational_cases(name, field_name, rule) -> Iterator[FormCase]:
    if rule not in RELATIONAL_RULES:
        raise NoDerivation(f'no counter-example for rule {rule}')
    rejected, accepted = RELATIONAL_RULES[rule]
    for index, values in enumerate(rejected, start=1):
        yield FormCase(
            form=name,
            field=field_name,
            rule=rule,
            values=dict(values),
            note=f'counter-example-{index}',
        )
    for index, values in enumerate(accepted, start=1):
        yield FormCase(
            form=name,
            field=field_name,
            rule=None,
            values=dict(values),
            note=f'{rule}-bound-{index}',
        )
