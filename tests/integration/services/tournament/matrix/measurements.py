"""
What a full run measured: the number of xfailed cases per finding and
the test time per layer, read from the JUnit files of the shards and
kept in `matrix_measurements.json` for the overview.

Write it after a run with::

    uv run python -m tests.integration.services.tournament.matrix.measurements \
        JUNIT_DIR date=YYYY-MM-DD processes=N elapsed_seconds=S

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import json
import re
import sys
import xml.etree.ElementTree as ET  # nosec B405 - our own JUnit files


STATE_TABLES_ACTIONS = 'state tables (actions)'
MEASUREMENTS_FILE = Path(__file__).with_name('matrix_measurements.json')

LAYERS = {
    'test_layer_a': 'A',
    'test_layer_b': 'B',
    'test_layer_c': 'C',
    'test_state_match': STATE_TABLES_ACTIONS,
    'test_state_match_planned': STATE_TABLES_ACTIONS,
    'test_state_participant': STATE_TABLES_ACTIONS,
    'test_state_party': STATE_TABLES_ACTIONS,
    'test_state_stage': STATE_TABLES_ACTIONS,
    'test_state_situation': STATE_TABLES_ACTIONS,
    'test_state_pages': 'state tables (pages)',
    'test_permissions': 'permissions',
    'test_crossing_t1': 'T1',
    'test_crossing_t2a': 'T2a',
    'test_crossing_t2b': 'T2b',
    'test_crossing_t3': 'T3',
    'test_crossing_t4': 'T4',
    'test_crossing_t5': 'T5',
}
OTHER = 'other'
# A finding is named in kebab case at the start of a reason, or after
# `; ` or `, ` where a reason lists several.
_FINDING = re.compile(
    r'(?:^|; |, |reason: |\[XFAIL )([a-z][a-z0-9]*(?:-[a-z0-9]+)+)'
    r'(?=: | \(\d+ cases\)|, |$)'
)


def measure(junit_dir: Path) -> dict:
    tests: Counter = Counter()
    seconds: Counter = Counter()
    findings: Counter = Counter()
    for path in sorted(junit_dir.glob('shard_*.xml')):
        root = ET.parse(path).getroot()  # noqa: S314  # nosec B314 - own files
        for case in root.iter('testcase'):
            module = (case.get('classname') or '').rsplit('.', 1)[-1]
            layer = LAYERS.get(module, OTHER)
            tests[layer] += 1
            seconds[layer] += float(case.get('time') or 0)
            for finding in _xfailed_findings(case):
                findings[finding] += 1
    return {
        'layers': {
            layer: {'tests': tests[layer], 'seconds': round(seconds[layer])}
            for layer in sorted(tests)
        },
        'xfailed_per_finding': dict(sorted(findings.items())),
    }


def _xfailed_findings(case) -> set[str]:
    for child in case:
        if child.tag == 'skipped' and child.get('type') == 'pytest.xfail':
            return set(_FINDING.findall(child.get('message') or ''))
    return set()


def load() -> dict | None:
    if not MEASUREMENTS_FILE.exists():
        return None
    return json.loads(MEASUREMENTS_FILE.read_text(encoding='utf-8'))


def render(measured: dict | None) -> list[str]:
    """The section of the overview."""
    if measured is None:
        return ['No full run measured yet.']
    lines = [
        (
            f'Full run of {measured.get("date", "?")}, '
            f'{measured.get("processes", "?")} processes, '
            f'{measured.get("elapsed_seconds", "?")} s wall time.'
        ),
        '',
        '| Layer | Tests | Test time (s, summed) |',
        '|---|---|---|',
    ]
    lines += [
        f'| {layer} | {values["tests"]} | {values["seconds"]} |'
        for layer, values in measured['layers'].items()
    ]
    lines += ['', '| Finding | xfailed cases |', '|---|---|']
    lines += [
        f'| {finding} | {count} |'
        for finding, count in measured['xfailed_per_finding'].items()
    ]
    return lines


def main(argv: list[str]) -> None:
    measured = measure(Path(argv[0]))
    extra = dict(arg.split('=', 1) for arg in argv[1:])
    measured = extra | measured
    MEASUREMENTS_FILE.write_text(
        json.dumps(measured, indent=2, ensure_ascii=False) + '\n',
        encoding='utf-8',
    )


if __name__ == '__main__':
    main(sys.argv[1:])
