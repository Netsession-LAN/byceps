"""
Inventory of the parts of the tournament system that only the running
applications know: database tables with their columns and uniqueness
rules (from the SQLAlchemy mappers), template filters and template
globals (from the Jinja environments), and configuration options.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
import dataclasses
import inspect

from flask import Flask
from sqlalchemy import Index, Table, UniqueConstraint

from byceps.config.models import TournamentConfig
from byceps.database import db

from .inventory_routes import module_path
from .inventory_static import PACKAGE, ROOT, Entry


PACKAGE_MODULE = 'byceps.services.tournament'
CONFIG_ORIGIN = 'byceps/config/models.py'


def collect_table_entries() -> Iterator[Entry]:
    for mapper in db.Model.registry.mappers:
        model = mapper.class_
        table = mapper.local_table
        if not model.__module__.startswith(PACKAGE_MODULE) or not isinstance(
            table, Table
        ):
            continue
        yield module_path(model.__module__), table.name, _table_details(table)


def _table_details(table: Table) -> dict[str, list[str]]:
    return {
        'columns': sorted(column.name for column in table.columns),
        'primary_key': [column.name for column in table.primary_key.columns],
        'unique': sorted(_unique_rules(table)),
    }


def _unique_rules(table: Table) -> set[str]:
    """Unique constraints and unique indexes, including those declared
    with `unique=True` on a single column."""
    rules = {
        'unique(' + ', '.join(c.name for c in constraint.columns) + ')'
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    }
    rules |= {
        'unique index(' + ', '.join(c.name for c in index.columns) + ')'
        for index in table.indexes
        if isinstance(index, Index) and index.unique
    }
    rules |= {
        f'unique({column.name})'
        for column in table.columns
        if column.unique and not column.index
    }
    return rules


def collect_jinja_entries(
    apps_on: dict[str, Flask], apps_off: dict[str, Flask], kind: str
) -> Iterator[Entry]:
    """Template filters (`kind='filters'`) or globals (`kind='globals'`)
    that exist only with the tournament system switched on."""
    for app_name, app in sorted(apps_on.items()):
        existing = getattr(apps_off[app_name].jinja_env, kind)
        for name, obj in sorted(getattr(app.jinja_env, kind).items()):
            if name in existing:
                continue
            yield _origin_of(obj, name), f'{app_name} {name}', None


def _origin_of(obj, name: str) -> str:
    target = inspect.unwrap(getattr(obj, 'func', obj))
    module = getattr(target, '__module__', None)
    if module is None:
        return _registering_path(name)
    return module_path(module)


def _registering_path(name: str) -> str:
    """Where a plain value (which has no module of its own) is
    registered: the first tournament source file that names it."""
    quoted = (f"'{name}'", f'"{name}"')
    for path in sorted(PACKAGE.rglob('*.py')):
        text = path.read_text(encoding='utf-8')
        if any(q in text for q in quoted):
            return path.relative_to(ROOT).as_posix()
    return module_path(PACKAGE_MODULE)


def collect_config_entries() -> Iterator[Entry]:
    for field in dataclasses.fields(TournamentConfig):
        yield CONFIG_ORIGIN, f'tournament.{field.name}', None
