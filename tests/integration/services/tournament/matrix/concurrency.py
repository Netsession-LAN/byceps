"""
Run actions of the tournament system really at the same time, and
record which tables each of them reads and writes (concurrent pairs,
proof N12).

Every action runs in a thread of its own, with its own application
context and so its own database session, connection and transaction.
All threads start on one signal. Each one is then held right before
its first write (`INSERT`, `UPDATE`, `DELETE`) until every other
action has reached its first write or has ended: both have done their
checks before either writes, which is the moment a check-then-write
race needs. If an action cannot get there because it waits for a lock
the other one holds (seen in `pg_stat_activity`), the hold ends at
once – the lock did its work, and the run notes that the actions were
serialized. `HOLD_SECONDS` only bounds the hold for anything else.
A run may name the tables whose writes count (`holds_on`): a request
writes to other tables (the login session) before the action begins.

The recorder notes, per action, the tables of every statement: read
(any `SELECT`, also `… FOR UPDATE`) or written.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
import re
import threading
import time
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine

from byceps.database import db


HOLD_SECONDS = 30.0
POLL_SECONDS = 0.05
JOIN_SECONDS = 120.0
WRITE_VERBS = ('INSERT', 'UPDATE', 'DELETE')
_TABLE = re.compile(
    r'\b(?:FROM|JOIN|INTO|UPDATE)\s+"?([a-z_][a-z0-9_]*)"?', re.IGNORECASE
)
_LOCAL = threading.local()
_INSTALLED: list[bool] = []


@dataclass(kw_only=True)
class Outcome:
    """What one action did when run together with the others."""

    result: str = ''  # `ok`, `err: <message>`, `returned`
    error: str | None = None  # an exception that escaped the action
    reads: set[str] = field(default_factory=set)
    writes: set[str] = field(default_factory=set)
    held: bool = False  # waited before its first write

    @property
    def kind(self) -> str:
        if self.error is not None:
            return 'exception'
        return self.result.split(':', 1)[0]


@dataclass(kw_only=True)
class Run:
    outcomes: list[Outcome]
    together: bool  # all reached their first write before any wrote

    def kinds(self) -> list[str]:
        return sorted(outcome.kind for outcome in self.outcomes)


class _Hold:
    """Hold every action before its first write until all have
    reached theirs, ended, or wait for a lock in the database."""

    def __init__(self, count: int) -> None:
        self._condition = threading.Condition()
        self._pending = count
        self._pids: dict[int, int] = {}  # thread → backend PID
        self._arrived: set[int] = set()  # threads that wrote or ended
        self.together = True

    def note_pid(self, pid: int) -> None:
        with self._condition:
            self._pids.setdefault(threading.get_ident(), pid)

    def arrive(self) -> None:
        with self._condition:
            self._pending -= 1
            self._arrived.add(threading.get_ident())
            self._condition.notify_all()
        deadline = time.monotonic() + HOLD_SECONDS
        while time.monotonic() < deadline:
            with self._condition:
                if self._condition.wait_for(
                    lambda: self._pending <= 0, timeout=POLL_SECONDS
                ):
                    return
            if self._others_wait_for_locks():
                break
        self.together = False

    def leave(self) -> None:
        with self._condition:
            self._pending -= 1
            self._arrived.add(threading.get_ident())
            self._condition.notify_all()

    def _others_wait_for_locks(self) -> bool:
        with self._condition:
            pids = [
                pid
                for thread, pid in self._pids.items()
                if thread not in self._arrived
            ]
            waiting = self._pending
        if not pids or len(pids) < waiting:
            return False
        return all(_waits_for_lock(pid) for pid in pids)


def _waits_for_lock(pid: int) -> bool:
    connection = db.engine.raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            'SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s',
            (pid,),
        )
        row = cursor.fetchone()
        connection.rollback()
    finally:
        connection.close()
    return row is not None and row[0] == 'Lock'


@dataclass(kw_only=True)
class _ThreadState:
    hold: _Hold
    outcome: Outcome
    arrived: bool = False
    holds_on: Callable[[str], bool] | None = None  # `None`: every table


def install() -> None:
    """Listen to the statements of all connections (once)."""
    if not _INSTALLED:
        event.listen(Engine, 'before_cursor_execute', _on_statement)
        _INSTALLED.append(True)


def _on_statement(conn, cursor, statement, parameters, context, many):
    state: _ThreadState | None = getattr(_LOCAL, 'state', None)
    if state is None:
        return
    state.hold.note_pid(conn.connection.dbapi_connection.info.backend_pid)
    verb = statement.lstrip().split(None, 1)[0].upper() if statement else ''
    tables = _TABLE.findall(statement)
    if verb in WRITE_VERBS and tables:
        state.outcome.writes.add(tables[0])
        state.outcome.reads.update(tables[1:])
        counts = state.holds_on is None or state.holds_on(tables[0])
        if counts and not state.arrived:
            state.arrived = True
            state.outcome.held = True
            state.hold.arrive()
    else:
        state.outcome.reads.update(tables)


def describe(value: Any) -> str:
    if hasattr(value, 'is_ok') and hasattr(value, 'unwrap_err'):
        return 'ok' if value.is_ok() else f'err: {value.unwrap_err()}'
    return 'returned'


def run_together(
    app,
    actions: Sequence[Callable[[], Any]],
    holds_on: Callable[[str], bool] | None = None,
) -> Run:
    """Run the actions at the same time; return their outcomes in the
    order given."""
    install()
    db.session.commit()  # the caller's transaction must not hold locks
    hold = _Hold(len(actions))
    start = threading.Barrier(len(actions))
    outcomes = [Outcome() for _ in actions]
    threads = [
        threading.Thread(
            target=_run_action,
            args=(
                app,
                action,
                start,
                _ThreadState(hold=hold, outcome=outcome, holds_on=holds_on),
            ),
            daemon=True,
        )
        for action, outcome in zip(actions, outcomes, strict=True)
    ]
    for thread in threads:
        thread.start()
    for thread, outcome in zip(threads, outcomes, strict=True):
        thread.join(JOIN_SECONDS)
        if thread.is_alive():
            outcome.error = f'still running after {JOIN_SECONDS:.0f} s'
    db.session.expire_all()
    return Run(outcomes=outcomes, together=hold.together)


def run_one(app, action: Callable[[], Any]) -> Outcome:
    """Run an action alone, in its own session, recording its tables."""
    install()
    db.session.commit()
    outcome = Outcome()
    hold = _Hold(1)
    thread = threading.Thread(
        target=_run_action,
        args=(
            app,
            action,
            threading.Barrier(1),
            _ThreadState(hold=hold, outcome=outcome),
        ),
        daemon=True,
    )
    thread.start()
    thread.join(JOIN_SECONDS)
    db.session.expire_all()
    return outcome


def _run_action(app, action, start, state: _ThreadState) -> None:
    with app.app_context():
        _LOCAL.state = state
        try:
            start.wait()
            state.outcome.result = describe(action())
        except Exception as exc:  # noqa: BLE001 - the outcome to check
            db.session.rollback()
            state.outcome.error = f'{type(exc).__name__}: {exc}'[:300]
        finally:
            _LOCAL.state = None
            if not state.arrived:
                state.hold.leave()
            db.session.remove()
