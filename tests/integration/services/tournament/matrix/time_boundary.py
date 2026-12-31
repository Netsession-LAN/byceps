"""
Run one comparing time site of proof N14 at its boundary: one second
before, at, and one second after the moment it compares with.

`at_boundary()` freezes the clock like `determinism.frozen_clock()`,
but labels only the clock reads of the site under test with the phase;
every other site read in the same block counts as merely frozen. So a
page that reads three clocks proves the boundary of one, not of all
three. It also fails if the site under test was not read at all.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta

from flask import template_rendered
from sqlalchemy import update

from byceps.database import db
from byceps.services.tournament.dbmodels import DbTournament

from .determinism import AFTER, AT, BEFORE, FROZEN, STATE, frozen_clock


SECOND = timedelta(seconds=1)
PHASES = (BEFORE, AT, AFTER)
OFFSETS = {BEFORE: -SECOND, AT: timedelta(0), AFTER: SECOND}
# A moment far from the real clock, so no setup step crosses it.
BOUNDARY = datetime(2027, 3, 1, 18, 0, 0)
SERVICE = 'byceps/services/tournament/'


def site(path: str, function: str) -> str:
    """The site as the inventory names it."""
    return f'{SERVICE}{path}:{function}'


def moment(label: str, boundary: datetime = BOUNDARY) -> datetime:
    return boundary + OFFSETS[label]


@contextmanager
def at_boundary(time_site: str, label: str, when: datetime) -> Iterator[None]:
    before = set(STATE.clock_reads)
    with frozen_clock(when, label=label):
        yield
    new = STATE.clock_reads - before
    for read_site, phase in new:
        if read_site != time_site and phase == label:
            STATE.clock_reads.discard((read_site, phase))
            STATE.clock_reads.add((read_site, FROZEN))
    assert (time_site, label) in STATE.clock_reads, (
        f'{time_site} was not run {label} the boundary'
    )


def set_tournament_times(tournament_id, **values) -> None:
    db.session.execute(
        update(DbTournament).filter_by(id=tournament_id).values(**values)
    )
    db.session.commit()


@contextmanager
def rendered_contexts(app) -> Iterator[list[dict]]:
    """The contexts of the templates the app renders in the block."""
    contexts: list[dict] = []

    def record(sender, template, context, **extra) -> None:
        contexts.append(dict(context))

    template_rendered.connect(record, app, weak=False)
    try:
        yield contexts
    finally:
        template_rendered.disconnect(record, app)


def find_value(contexts: list[dict], key: str):
    """The first value stored under the key, also inside dicts."""
    for context in contexts:
        found = _find(context, key, depth=3)
        if found is not _MISSING:
            return found
    raise AssertionError(f'no template context holds {key!r}')


_MISSING = object()


def _find(value, key: str, depth: int):
    if isinstance(value, dict):
        if key in value:
            return value[key]
        if depth > 0:
            for inner in value.values():
                found = _find(inner, key, depth - 1)
                if found is not _MISSING:
                    return found
    return _MISSING
