"""
Run service calls really at the same time, to prove that they lock.

Every call runs in a thread of its own, with its own application
context and so its own database session and transaction. All threads
start together. Each one is then held right before its first write
(`INSERT`, `UPDATE`, `DELETE`) until every other call has reached its
first write, has ended, or waits for a lock in the database: both have
done their checks before either writes – the moment a check-then-write
race needs. Without a lock, both pass the same check; with one, the
second waits and checks after the first has committed.

`run_at_once_after` holds each call at another point instead: right
after it has called a given function (e.g. a check that follows the
writes, such as "is the stage completed now?").

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
import threading
import time
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine

from byceps.database import db


HOLD_SECONDS = 20.0
POLL_SECONDS = 0.05
JOIN_SECONDS = 60.0
_WRITE_VERBS = frozenset({'INSERT', 'UPDATE', 'DELETE'})
_LOCAL = threading.local()
_INSTALLED: list[bool] = []


@dataclass(kw_only=True)
class Outcome:
    value: Any = None
    error: str | None = None  # an exception that escaped the call

    @property
    def ok(self) -> bool:
        return self.error is None and _is_ok(self.value)


def _is_ok(value: Any) -> bool:
    return not hasattr(value, 'is_ok') or value.is_ok()


class _Hold:
    def __init__(self, count: int) -> None:
        self._condition = threading.Condition()
        self._pending = count
        self._pids: dict[int, int] = {}
        self._arrived: set[int] = set()

    def note_pid(self, pid: int) -> None:
        with self._condition:
            self._pids.setdefault(threading.get_ident(), pid)

    def arrive(self) -> None:
        self.leave()
        deadline = time.monotonic() + HOLD_SECONDS
        while time.monotonic() < deadline:
            with self._condition:
                if self._condition.wait_for(
                    lambda: self._pending <= 0, timeout=POLL_SECONDS
                ):
                    return
            if self._others_wait_for_locks():
                return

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
    arrived: bool = False
    at_first_write: bool = True  # else at the point `run_at_once_after` names


def _install() -> None:
    if not _INSTALLED:
        event.listen(Engine, 'before_cursor_execute', _on_statement)
        _INSTALLED.append(True)


def _on_statement(conn, cursor, statement, parameters, context, many):
    state: _ThreadState | None = getattr(_LOCAL, 'state', None)
    if state is None:
        return
    state.hold.note_pid(conn.connection.dbapi_connection.info.backend_pid)
    verb = statement.lstrip().split(None, 1)[0].upper() if statement else ''
    if verb in _WRITE_VERBS and state.at_first_write and not state.arrived:
        state.arrived = True
        state.hold.arrive()


def run_at_once(app, calls: Sequence[Callable[[], Any]]) -> list[Outcome]:
    """Run the calls at the same time; return their outcomes in the
    order given."""
    return _run_all(app, calls, at_first_write=True)


def run_at_once_after(
    app, calls: Sequence[Callable[[], Any]], owner: Any, name: str
) -> list[Outcome]:
    """Run the calls at the same time, but hold each one right after it
    has called `owner.name` (instead of before its first write) – e.g.
    after a check that comes after the writes."""
    original = getattr(owner, name)

    def hold_after(*args, **kwargs):
        value = original(*args, **kwargs)
        state: _ThreadState | None = getattr(_LOCAL, 'state', None)
        if state is not None and not state.arrived:
            state.arrived = True
            state.hold.arrive()
        return value

    setattr(owner, name, hold_after)
    try:
        return _run_all(app, calls, at_first_write=False)
    finally:
        setattr(owner, name, original)


def _run_all(
    app, calls: Sequence[Callable[[], Any]], *, at_first_write: bool
) -> list[Outcome]:
    _install()
    db.session.commit()  # the caller's transaction must not hold locks
    hold = _Hold(len(calls))
    start = threading.Barrier(len(calls))
    outcomes = [Outcome() for _ in calls]
    threads = [
        threading.Thread(
            target=_run,
            args=(
                app,
                call,
                start,
                _ThreadState(hold=hold, at_first_write=at_first_write),
                outcome,
            ),
            daemon=True,
        )
        for call, outcome in zip(calls, outcomes, strict=True)
    ]
    for thread in threads:
        thread.start()
    for thread, outcome in zip(threads, outcomes, strict=True):
        thread.join(JOIN_SECONDS)
        if thread.is_alive():
            outcome.error = f'still running after {JOIN_SECONDS:.0f} s'
    db.session.expire_all()
    return outcomes


def _run(app, call, start, state: _ThreadState, outcome: Outcome) -> None:
    with app.app_context():
        _LOCAL.state = state
        try:
            start.wait()
            outcome.value = call()
        except Exception as exc:  # noqa: BLE001 - the outcome to check
            db.session.rollback()
            outcome.error = f'{type(exc).__name__}: {exc}'[:300]
        finally:
            _LOCAL.state = None
            if not state.arrived:
                state.hold.leave()
            db.session.remove()


def count_ok(outcomes: Sequence[Outcome]) -> int:
    return sum(outcome.ok for outcome in outcomes)


def errors(outcomes: Sequence[Outcome]) -> list[str]:
    return [outcome.error for outcome in outcomes if outcome.error]


class _AfterOther:
    """Hold the outer call at its first write until the inner call has
    ended or waits for a lock."""

    def __init__(self) -> None:
        self.go_inner = threading.Event()
        self.inner_done = threading.Event()
        self.inner_pid: int | None = None

    def note_pid(self, pid: int) -> None:
        if getattr(_LOCAL, 'inner', False) and self.inner_pid is None:
            self.inner_pid = pid

    def arrive(self) -> None:
        if getattr(_LOCAL, 'inner', False):
            return
        self.go_inner.set()
        deadline = time.monotonic() + HOLD_SECONDS
        while time.monotonic() < deadline:
            if self.inner_done.wait(POLL_SECONDS):
                return
            if self.inner_pid is not None and _waits_for_lock(self.inner_pid):
                return

    def leave(self) -> None:
        if not getattr(_LOCAL, 'inner', False):
            self.go_inner.set()


class _NoBarrier:
    def wait(self) -> None:
        # Nothing to wait for.
        pass


def run_between(
    app, outer: Callable[[], Any], inner: Callable[[], Any]
) -> list[Outcome]:
    """Run `outer` up to its first write, then `inner` until it ends or
    waits for a lock, then the rest of `outer`; return both outcomes.

    Without a lock taken before that write, `inner` lands in the middle
    of `outer`; with one, it waits and comes after it.
    """
    _install()
    db.session.commit()
    hold = _AfterOther()
    outcomes = [Outcome(), Outcome()]

    def run_outer() -> None:
        _run(app, outer, _NoBarrier(), _ThreadState(hold=hold), outcomes[0])

    def run_inner() -> None:
        hold.go_inner.wait(JOIN_SECONDS)
        _LOCAL.inner = True
        try:
            state = _ThreadState(hold=hold, arrived=True)
            _run(app, inner, _NoBarrier(), state, outcomes[1])
        finally:
            hold.inner_done.set()

    threads = [
        threading.Thread(target=run_outer, daemon=True),
        threading.Thread(target=run_inner, daemon=True),
    ]
    for thread in threads:
        thread.start()
    for thread, outcome in zip(threads, outcomes, strict=True):
        thread.join(JOIN_SECONDS)
        if thread.is_alive():
            outcome.error = f'still running after {JOIN_SECONDS:.0f} s'
    db.session.expire_all()
    return outcomes
