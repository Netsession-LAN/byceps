"""
Crossing, separation check B3 (cross check): the full cross product of
the table values – every valid core × every boundary number of
participants of the core × every value of every switch
(`cases.switch_parameters`, `cases.is_allowed`) – as complete
lifecycles, once in one go. A violation the subspaces T1–T5 did not
find disproves the separation.

The run takes days (see the estimate below); it has its own marker
`tournament_cross_check` and is only started on purpose. The cases are
numbered in the generator's order (`B3-0000123`) and written into the
result book like the subspaces; a run can be resumed.

Estimate: `python -m tests.integration.services.tournament.matrix.crossing_b3
JUNIT_DIR` reads the times of a measured sample (`-k B3-sample`) and
extrapolates to all cases and 24 processes.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from functools import cache
from itertools import islice, product
from pathlib import Path
import sys

from .cases import Case, is_allowed, Switches, switch_parameters
from .expectations import participant_counts


GROUP_SIZE = 200
SAMPLE_SIZE = 48
PROCESSES = 24


@dataclass(frozen=True, kw_only=True)
class CrossCheckCase:
    number: int
    case: Case

    @property
    def id(self) -> str:
        return f'B3-{self.number:07d}'


def _rows() -> Iterator[dict]:
    parameters = switch_parameters()
    names = [parameter.name for parameter in parameters]
    for values in product(*(parameter.values for parameter in parameters)):
        row = dict(zip(names, values, strict=True))
        if is_allowed(row):
            yield row


def b3_cases() -> Iterator[CrossCheckCase]:
    """All cases, lazily (more than half a million)."""
    number = 0
    for row in _rows():
        core = row.pop('core')
        switches = Switches(**row)
        for count in participant_counts(core):
            yield CrossCheckCase(
                number=number,
                case=Case(
                    layer='B3', core=core, count=count, switches=switches
                ),
            )
            number += 1


@cache
def b3_count() -> int:
    return sum(1 for _ in b3_cases())


def b3_groups() -> list[tuple[int, int]]:
    """(first number, last number + 1) of each test of the full run."""
    total = b3_count()
    return [
        (start, min(start + GROUP_SIZE, total))
        for start in range(0, total, GROUP_SIZE)
    ]


def b3_slice(start: int, stop: int) -> list[CrossCheckCase]:
    return list(islice(b3_cases(), start, stop))


def b3_sample(size: int = SAMPLE_SIZE) -> list[CrossCheckCase]:
    """Every n-th case: the measured sample for the estimate."""
    step = max(1, b3_count() // size)
    return list(islice(b3_cases(), 0, None, step))[:size]


# --- estimate ------------------------------------------------------------


def estimate(junit_dir: Path) -> dict:
    import xml.etree.ElementTree as ET  # nosec B405 - our own JUnit files

    seconds = []
    for path in sorted(junit_dir.glob('shard_*.xml')):
        root = ET.parse(path).getroot()  # noqa: S314  # nosec B314 - own files
        for case in root.iter('testcase'):
            if 'B3-sample' in (case.get('name') or ''):
                seconds.append(float(case.get('time') or 0))
    total = b3_count()
    mean = sum(seconds) / len(seconds) if seconds else 0.0
    core_hours = mean * total / 3600
    return {
        'cases': total,
        'sample': len(seconds),
        'mean_seconds_per_case': round(mean, 2),
        'core_hours': round(core_hours, 1),
        f'wall_hours_with_{PROCESSES}_processes': round(
            core_hours / PROCESSES, 1
        ),
    }


if __name__ == '__main__':
    print(estimate(Path(sys.argv[1])))
