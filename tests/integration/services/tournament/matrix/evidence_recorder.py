"""
A pytest plugin that records what the tests of the tournament system
touch: requests (route, method, outcome), rendered templates and the
template blocks entered, sent signals, written protocol actions, stored
state values (also of bulk updates), tables that got rows, submitted
forms (valid, or invalid per validation rule), and the time and random
sites with the clock phase or seed they ran under.

It writes one evidence file per test process into the directory given
by `TOURNAMENT_EVIDENCE_DIR`; `completeness.py` evaluates the files
against the inventory. Load it for any tournament test run::

    TOURNAMENT_EVIDENCE_DIR=/tmp/evidence uv run pytest \
        -p tests.integration.services.tournament.matrix.evidence_recorder \
        tests/...

Nothing is recorded (and nothing is changed) without the variable.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import uuid

from flask import request, request_finished, template_rendered
import jinja2
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.sql.dml import Insert, Update
from wtforms import Field
from wtforms.validators import StopValidation, ValidationError

from . import determinism
from .template_blocks import HIT_FUNCTION, instrument, tournament_template_path


EVIDENCE_VARIABLE = 'TOURNAMENT_EVIDENCE_DIR'
TABLE_PREFIX = 'tournament'
STATE_COLUMNS = frozenset(
    {
        'status',
        'state',
        'checkin_state',
        'role',
        'kind',
        'type',
        'mode',
        'registration_mode',
        'coin_charge_mode',
        'coin_refund_policy',
    }
)
LOGIN_PATH_MARKER = '/authentication/log_in'


class Evidence:
    def __init__(self) -> None:
        self.requests: set[tuple[str, str, str, str]] = set()
        self.templates: set[str] = set()
        self.signals: set[str] = set()
        self.audit_actions: set[str] = set()
        self.state_values: set[tuple[str, str, str]] = set()
        self.tables: set[str] = set()
        self.form_fields: set[tuple[str, str, str]] = set()
        self.template_blocks: set[str] = set()
        self.clock_reads: set[tuple[str, str]] = set()
        self.random_draws: set[tuple[str, str]] = set()
        self.matrix_cells: set[str] = set()
        self.unique_attacks: set[str] = set()

    def as_json(self) -> dict:
        return {
            name: sorted(list(item) if isinstance(item, tuple) else item
                            for item in values)
            for name, values in vars(self).items()
        }  # fmt: skip


_EVIDENCE = Evidence()


def record_matrix_cell(cell: str) -> None:
    """Note that a cell of a target table (state or permission table) ran."""
    _EVIDENCE.matrix_cells.add(cell)


def record_unique_attack(rule: str) -> None:
    """Note that two actions attacked a uniqueness rule at once (N12)."""
    _EVIDENCE.unique_attacks.add(rule)


def pytest_configure() -> None:
    if not os.environ.get(EVIDENCE_VARIABLE):
        return
    request_finished.connect(_on_request_finished, weak=False)
    template_rendered.connect(_on_template_rendered, weak=False)
    _count_template_blocks()
    _connect_tournament_signals()
    _listen_to_database_writes()
    _wrap_form_validation()


def pytest_runtest_setup() -> None:
    """Fixed randomness for every test; clock and randomness replaced
    in all modules loaded so far."""
    if not os.environ.get(EVIDENCE_VARIABLE):
        return
    determinism.install()
    determinism.reseed()


def pytest_sessionfinish() -> None:
    directory = os.environ.get(EVIDENCE_VARIABLE)
    if not directory:
        return
    path = Path(directory)
    path.mkdir(parents=True, exist_ok=True)
    target = path / f'evidence-{os.getpid()}-{uuid.uuid4().hex[:8]}.json'
    _EVIDENCE.clock_reads = determinism.STATE.clock_reads
    _EVIDENCE.random_draws = determinism.STATE.random_draws
    target.write_text(json.dumps(_EVIDENCE.as_json()), encoding='utf-8')


# --- requests and templates ---------------------------------------------


def _on_request_finished(sender, response, **extra) -> None:
    rule = request.url_rule
    if rule is None:
        return
    mode = getattr(getattr(sender, 'byceps_app_mode', None), 'name', '?')
    _EVIDENCE.requests.add(
        (mode, rule.rule, request.method, classify_response(response))
    )


def classify_response(response) -> str:
    """`ok`, `refused` (401/403/404 or redirect to the login), or the
    status code of anything else."""
    status = response.status_code
    location = response.headers.get('Location', '') or ''
    if 300 <= status < 400 and LOGIN_PATH_MARKER in location:
        return 'refused'
    if status < 400:
        return 'ok'
    if status in {401, 403, 404}:
        return 'refused'
    return str(status)


def _on_template_rendered(sender, template, context, **extra) -> None:
    if template.name:
        _EVIDENCE.templates.add(template.name)


def _count_template_blocks() -> None:
    original = jinja2.Environment.preprocess

    def preprocess(self, source, name=None, filename=None):
        source = original(self, source, name, filename)
        path = tournament_template_path(filename)
        if path is None:
            return source
        self.globals.setdefault(HIT_FUNCTION, _on_template_block)
        return instrument(source, path)

    jinja2.Environment.preprocess = preprocess


def _on_template_block(block_id: str) -> str:
    _EVIDENCE.template_blocks.add(block_id)
    return ''


# --- signals ------------------------------------------------------------


def _connect_tournament_signals() -> None:
    from byceps.services.tournament.signals import tournament_signals

    for name, signal in tournament_signals.items():
        signal.connect(_signal_receiver(name), weak=False)


def _signal_receiver(name: str):
    def receive(sender, **kwargs) -> None:
        _EVIDENCE.signals.add(name)

    return receive


# --- database -------------------------------------------------------------


def _listen_to_database_writes() -> None:
    from byceps.database import db

    for event_name in ('after_insert', 'after_update'):
        event.listen(db.Model, event_name, _on_write, propagate=True)
    event.listen(Engine, 'before_execute', _on_execute)


def _on_write(mapper, connection, target) -> None:
    table = mapper.local_table.name
    if not table.startswith(TABLE_PREFIX):
        return
    _EVIDENCE.tables.add(table)
    for column in mapper.columns:
        if column.key in STATE_COLUMNS:
            value = getattr(target, column.key, None)
            if isinstance(value, str):
                _EVIDENCE.state_values.add((table, column.key, value))
    action = getattr(target, 'action', None)
    if table == 'tournament_audit_log' and isinstance(action, str):
        _EVIDENCE.audit_actions.add(action)


def _on_execute(conn, statement, multiparams, params, options) -> None:
    """Bulk inserts and updates (statements without ORM objects)."""
    if not isinstance(statement, Insert | Update):
        return
    table = getattr(statement.table, 'name', '')
    if not table.startswith(TABLE_PREFIX):
        return
    for values in _statement_values(statement, multiparams, params):
        if values:
            _EVIDENCE.tables.add(table)
        for key, value in values.items():
            if key in STATE_COLUMNS and isinstance(value, str):
                _EVIDENCE.state_values.add((table, key, value))


def _statement_values(statement, multiparams, params) -> list[dict]:
    inline = {}
    for key, value in (getattr(statement, '_values', None) or {}).items():
        name = getattr(key, 'key', key)
        inline[name] = getattr(value, 'value', value)
    rows = [dict(p) for p in multiparams if isinstance(p, dict)]
    rows += [dict(p) for group in multiparams if isinstance(group, list)
                for p in group if isinstance(p, dict)]  # fmt: skip
    if isinstance(params, dict):
        rows.append(dict(params))
    return [{**inline, **row} for row in rows] or [inline]


# --- forms --------------------------------------------------------------


def _wrap_form_validation() -> None:
    from wtforms import Form

    original = Form.validate

    def validate(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        _record_form(self)
        return result

    Form.validate = validate

    original_chain = Field._run_validation_chain

    def run_validation_chain(self, form, validators):
        recording = [_recording_validator(v) for v in validators]
        return original_chain(self, form, recording)

    Field._run_validation_chain = run_validation_chain


def rule_name(validator) -> str:
    name = getattr(validator, '__name__', None)
    return name if isinstance(name, str) else type(validator).__name__


def _recording_validator(validator):
    def validate(form, field) -> None:
        try:
            validator(form, field)
        except StopValidation as error:
            if error.args and error.args[0]:
                _record_rule(form, field, validator)
            raise
        except ValidationError:
            _record_rule(form, field, validator)
            raise

    return validate


def _record_rule(form, field, validator) -> None:
    form_class = type(form)
    if 'tournament' not in form_class.__module__:
        return
    name = f'{form_class.__module__}:{form_class.__qualname__}'
    outcome = f'invalid:{rule_name(validator)}'
    _EVIDENCE.form_fields.add((name, field.short_name, outcome))


def _record_form(form) -> None:
    form_class = type(form)
    if 'tournament' not in form_class.__module__:
        return
    name = f'{form_class.__module__}:{form_class.__qualname__}'
    for field in form._fields.values():
        outcome = 'invalid' if field.errors else 'valid'
        _EVIDENCE.form_fields.add((name, field.short_name, outcome))
