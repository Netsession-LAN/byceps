"""
A frozen clock and fixed randomness for the tournament tests, and the
record of the time and random sites that ran under them.

`install()` replaces, in every loaded module of the tournament system,

-   `datetime` and `date` by subclasses whose `utcnow`/`now`/`today`
    return the frozen time (the real time while nothing is frozen),
-   `random` and `secrets` by stand-ins that draw from one generator,
    seeded with a fixed value while `fixed_randomness` is active.

Every call notes its site (`path:function`, as in the inventory) and
the clock phase or whether the randomness was seeded, so the
completeness proof N14 can tell which comparing time site was run at
its boundary (one second before, at, one second after) and which
random site ran without a fixed seed.

Usage in a test::

    for label, moment in boundary_moments(tournament.starts_at):
        with frozen_clock(moment, label=label):
            ...

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
import datetime as dt
import random as random_module
import secrets as secrets_module
import sys
from types import ModuleType


BYCEPS_PREFIX = 'byceps/'
MODULE_PREFIXES = ('byceps.services.tournament', 'byceps.cli.commands')
SEED = 20261221
REAL = 'real'
FROZEN = 'frozen'
BEFORE, AT, AFTER = 'before', 'at', 'after'
SEEDED, UNSEEDED = 'seeded', 'unseeded'

_real_datetime = dt.datetime
_real_date = dt.date


class _State:
    def __init__(self) -> None:
        self.frozen_at: dt.datetime | None = None
        self.phase = REAL
        self.rng: random_module.Random | None = None
        self.clock_reads: set[tuple[str, str]] = set()
        self.random_draws: set[tuple[str, str]] = set()


STATE = _State()


# --- sites ----------------------------------------------------------------


def caller_site(depth: int = 2) -> str | None:
    """`path:function` of the calling code if it belongs to the
    tournament system, as the inventory names its sites."""
    frame = sys._getframe(depth)
    path = frame.f_code.co_filename.replace('\\', '/')
    if BYCEPS_PREFIX not in path:
        return None
    relative = BYCEPS_PREFIX + path.rsplit(BYCEPS_PREFIX, 1)[1]
    if not _is_tournament_path(relative):
        return None
    return f'{relative}:{_function_name(frame.f_code.co_qualname)}'


def _is_tournament_path(path: str) -> bool:
    return path.startswith('byceps/services/tournament/') or (
        path.startswith('byceps/cli/commands/') and 'tournament' in path
    )


def _function_name(qualname: str) -> str:
    """Drop the parts Python adds for nested scopes; the inventory
    names the innermost `def` (lambdas and generator expressions
    belong to the function around them)."""
    parts = [
        part
        for part in qualname.split('.')
        if part != '<locals>' and not part.startswith('<')
    ]
    return '.'.join(parts) or '<module>'


# --- clock ------------------------------------------------------------------


class _InstanceCheck(type):
    """Keep `isinstance(value, datetime)` true for real values."""

    def __instancecheck__(cls, instance) -> bool:
        return isinstance(instance, cls.__mro__[1])

    def __subclasscheck__(cls, subclass) -> bool:
        return issubclass(subclass, cls.__mro__[1])


class RecordingDatetime(_real_datetime, metaclass=_InstanceCheck):
    @classmethod
    def utcnow(cls) -> dt.datetime:
        _note_clock_read()
        return _now()

    @classmethod
    def now(cls, tz=None) -> dt.datetime:
        _note_clock_read()
        if STATE.frozen_at is None:
            return _real_datetime.now(tz)
        if tz is None:
            return _now()
        return _now().replace(tzinfo=dt.UTC).astimezone(tz)


class RecordingDate(_real_date, metaclass=_InstanceCheck):
    @classmethod
    def today(cls) -> dt.date:
        _note_clock_read()
        return _now().date()


def _now() -> dt.datetime:
    if STATE.frozen_at is None:
        return _real_datetime.utcnow()
    frozen = STATE.frozen_at
    return _real_datetime(
        frozen.year, frozen.month, frozen.day,
        frozen.hour, frozen.minute, frozen.second, frozen.microsecond,
    )  # fmt: skip


def _note_clock_read() -> None:
    site = caller_site(3)
    if site is not None:
        STATE.clock_reads.add((site, STATE.phase))


@contextmanager
def frozen_clock(at: dt.datetime, *, label: str = FROZEN) -> Iterator[None]:
    """Freeze the clock of the tournament system at `at` (naive UTC)."""
    previous = STATE.frozen_at, STATE.phase
    STATE.frozen_at, STATE.phase = at, label
    try:
        yield
    finally:
        STATE.frozen_at, STATE.phase = previous


def boundary_moments(
    deadline: dt.datetime,
) -> list[tuple[str, dt.datetime]]:
    """One second before, at, and one second after a deadline."""
    second = dt.timedelta(seconds=1)
    return [
        (BEFORE, deadline - second),
        (AT, deadline),
        (AFTER, deadline + second),
    ]


# --- randomness ---------------------------------------------------------------


class _RandomStandIn(ModuleType):
    """Stands in for `random` in the modules of the tournament system."""

    def __getattr__(self, name: str):
        target = getattr(random_module, name)
        if not callable(target) or isinstance(target, type):
            return target

        def draw(*args, **kwargs):
            _note_random_draw()
            rng = STATE.rng
            source = rng if rng is not None else random_module
            return getattr(source, name)(*args, **kwargs)

        return draw


class _SecretsStandIn(ModuleType):
    """Stands in for `secrets`; draws from the seeded generator while
    the randomness is fixed."""

    def __getattr__(self, name: str):
        target = getattr(secrets_module, name)
        if not callable(target):
            return target

        def draw(*args, **kwargs):
            _note_random_draw()
            if STATE.rng is None:
                return target(*args, **kwargs)
            return _seeded_secret(name, STATE.rng, *args, **kwargs)

        return draw


def _seeded_secret(name: str, rng: random_module.Random, *args, **kwargs):
    size = args[0] if args else kwargs.get('nbytes', 32)
    if name == 'token_bytes':
        return rng.randbytes(size)
    if name == 'token_hex':
        return rng.randbytes(size).hex()
    if name == 'token_urlsafe':
        return rng.randbytes(size).hex()[: size + size // 3]
    if name == 'choice':
        return rng.choice(args[0])
    if name == 'randbelow':
        return rng.randrange(args[0])
    if name == 'randbits':
        return rng.getrandbits(args[0])
    raise NotImplementedError(f'secrets.{name} has no seeded stand-in')


def _note_random_draw() -> None:
    site = caller_site(3)
    if site is not None:
        seeded = SEEDED if STATE.rng is not None else UNSEEDED
        STATE.random_draws.add((site, seeded))


@contextmanager
def fixed_randomness(seed: int = SEED) -> Iterator[None]:
    previous = STATE.rng
    STATE.rng = random_module.Random(seed)  # noqa: S311
    try:
        yield
    finally:
        STATE.rng = previous


def reseed(seed: int = SEED) -> None:
    """Start the fixed generator anew (e.g. before every test)."""
    STATE.rng = random_module.Random(seed)  # noqa: S311


# --- installation -------------------------------------------------------------


_REPLACEMENTS = {
    'datetime': (_real_datetime, RecordingDatetime),
    'date': (_real_date, RecordingDate),
    'random': (random_module, _RandomStandIn('random')),
    'secrets': (secrets_module, _SecretsStandIn('secrets')),
}


def install() -> None:
    """Replace clock and randomness in all loaded modules of the
    tournament system (call again after more modules got loaded)."""
    for name, module in list(sys.modules.items()):
        if module is None or not name.startswith(MODULE_PREFIXES):
            continue
        if name.startswith('byceps.cli.') and 'tournament' not in name:
            continue
        namespace = vars(module)
        for attribute, (real, replacement) in _REPLACEMENTS.items():
            if namespace.get(attribute) is real:
                namespace[attribute] = replacement
