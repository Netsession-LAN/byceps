"""
The single completeness proofs N1–N18 (see `completeness.py`). Every
check returns the fields of a `Proof`.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from dataclasses import dataclass
import tomllib

from . import state_targets
from .crossing_book import book_dir, book_gaps
from .completeness_precise import (
    n4_template_blocks,
    n9_settings,
    n10_form_rules,
    n14_time_and_chance,
)
from .completeness_sources import (
    abstract_methods,
    coverage_files,
    doc_text,
    executed_functions,
    translation_gaps,
)
from .inventory_static import ROOT
from .permission_targets import FOREIGN_ID_FILE, load_rows, ROUTE_ROLE_FILE


EXCEPTIONS_FILE = (
    ROOT
    / 'tests/integration/services/tournament/matrix/coverage_exceptions.toml'
)
APP_MODES = {'admin': 'admin', 'site': 'site', 'api': 'api'}
TECHNICAL_COLUMNS = frozenset({'id', 'party_id', 'created_at', 'updated_at'})


@dataclass(frozen=True, kw_only=True)
class Inputs:
    inventory: dict
    evidence: dict[str, set]
    coverage: dict | None


def _proof(number, title, total, gaps, note='') -> dict:
    return {
        'number': number,
        'title': title,
        'total': total,
        'gaps': sorted(gaps),
        'note': note,
    }


def _not_measurable(number: str, title: str, note: str) -> dict:
    return _proof(number, title, None, [note], note)


# --- N1–N4 --------------------------------------------------------------


def n1_routes(inputs: Inputs) -> dict:
    seen = inputs.evidence.get('requests', set())
    outcomes = {(m, rule, method): set() for m, rule, method, _ in seen}
    for mode, rule, method, outcome in seen:
        outcomes[(mode, rule, method)].add(outcome)
    gaps = []
    for route in inputs.inventory['routes']:
        key = (APP_MODES[route['app']], route['rule'], route['method'])
        got = outcomes.get(key, set())
        name = f'{route["app"]} {route["method"]} {route["rule"]}'
        if 'ok' not in got:
            gaps.append(f'{name}: never successful')
        if route['guard'] != 'none' and 'refused' not in got:
            gaps.append(f'{name}: never refused ({route["guard"]})')
    return _proof(
        'N1', 'Every route called (success and refusal)',
        len(inputs.inventory['routes']), gaps,
    )  # fmt: skip


def n2_functions(inputs: Inputs) -> dict:
    functions = inputs.inventory['functions']
    if inputs.coverage is None:
        return _not_measurable('N2', 'Every function runs', 'no coverage.json')
    executed = executed_functions(inputs.coverage)
    abstract = abstract_methods()
    gaps = [f for f in functions if f not in executed and f not in abstract]
    note = f'{len(abstract)} abstract methods excepted (their body never runs)'
    return _proof('N2', 'Every function runs', len(functions), gaps, note)


def n3_branches(inputs: Inputs) -> dict:
    if inputs.coverage is None:
        return _not_measurable('N3', 'Lines and branches', 'no coverage.json')
    excepted = _exceptions() | _abstract_lines()
    gaps, total = [], 0
    for path, data in coverage_files(inputs.coverage):
        summary = data['summary']
        total += summary['num_statements'] + summary.get('num_branches', 0)
        gaps += [
            f'{path}:{line}'
            for line in data['missing_lines']
            if f'{path}:{line}' not in excepted
        ]
        gaps += [
            f'{path}:{a}->{b}'
            for a, b in data.get('missing_branches', [])
            if f'{path}:{a}->{b}' not in excepted
        ]
    note = (
        f'{len(excepted)} justified exceptions, the bodies of abstract '
        'methods included'
    )
    return _proof('N3', 'Lines and branches 100 %', total, gaps, note)


def _abstract_lines() -> set[str]:
    return {
        f'{name.split(":")[0]}:{line}'
        for name, lines in abstract_methods().items()
        for line in lines
    }


def _exceptions() -> set[str]:
    if not EXCEPTIONS_FILE.is_file():
        return set()
    data = tomllib.loads(EXCEPTIONS_FILE.read_text(encoding='utf-8'))
    return {entry['place'] for entry in data.get('exception', [])}


# --- N5–N8 --------------------------------------------------------------


def _missing(number, title, expected, seen, note='') -> dict:
    gaps = [item for item in expected if item not in seen]
    return _proof(number, title, len(expected), gaps, note)


def n5_signals(inputs: Inputs) -> dict:
    return _missing(
        'N5', 'Every signal sent', inputs.inventory['signals'],
        inputs.evidence.get('signals', set()),
        'receivers run via N2',
    )  # fmt: skip


def n6_notifications(inputs: Inputs) -> dict:
    return _proof(
        'N6', 'Notification kind × channel', 0, [],
        'belongs to `tournament-notifications` (target file of its own)',
    )  # fmt: skip


def n7_audit_actions(inputs: Inputs) -> dict:
    return _missing(
        'N7', 'Every audit action written',
        inputs.inventory['audit_actions'],
        inputs.evidence.get('audit_actions', set()),
    )  # fmt: skip


def n8_state_values(inputs: Inputs) -> dict:
    seen = {value for _, _, value in inputs.evidence.get('state_values', set())}
    expected = [
        f'{name.split(":")[1]}.{member}'
        for name, members in inputs.inventory['enums'].items()
        if name.endswith(tuple(f':{n}' for n in STATE_ENUMS))
        for member in members
    ]
    gaps = [item for item in expected if item.split('.')[1] not in seen]
    return _proof(
        'N8', 'Every state value in the database', len(expected), gaps,
        'values counted over all state columns, including bulk inserts and '
        'updates without ORM objects',
    )  # fmt: skip


STATE_ENUMS = (
    'TournamentStatus',
    'StageStatus',
    'MatchState',
    'ParticipantStatus',
    'CheckinState',
    'RegistrationState',
    'TeamMemberRole',
    'CoinLedgerEntryKind',
)


# --- N9–N12 -------------------------------------------------------------


def n11_tables(inputs: Inputs) -> dict:
    tables = list(inputs.inventory['tables'])
    proof = _missing(
        'N11', 'Every table written and cleared', tables,
        inputs.evidence.get('tables', set()),
    )  # fmt: skip
    proof['gaps'].append('deletion test with rows in all tables missing')
    return proof


def n12_unique_constraints(inputs: Inputs) -> dict:
    rules = [
        f'{table}: {rule}'
        for table, data in inputs.inventory['tables'].items()
        for rule in data['unique']
    ]
    attacked = inputs.evidence.get('unique_attacks', set())
    gaps = [f'{rule}: never attacked' for rule in rules if rule not in attacked]
    return _proof(
        'N12', 'Every unique constraint attacked concurrently',
        len(rules), gaps,
        'two actions in their own transactions, held before their first '
        'write until both got there (`concurrency.py`)',
    )  # fmt: skip


# --- N13–N18 ------------------------------------------------------------


def n13_commands(inputs: Inputs) -> dict:
    inventory = inputs.inventory
    expected = [f'command {c}' for c in inventory['commands']]
    expected += [f'timer {t}' for t in inventory['timer_tasks']]
    executed = (
        set()
        if inputs.coverage is None
        else executed_functions(inputs.coverage)
    )
    executed_names = {name.rsplit(':', 1)[1] for name in executed}
    gaps = [
        item
        for item in expected
        if item.split(' ', 1)[1].replace('-', '_') not in executed_names
    ]
    gaps += [
        f'command {c} without service in compose.yaml'
        for c in inventory['commands']
        if c not in inventory['compose_commands']
    ]
    return _proof(
        'N13', 'Every command, timer task, service', len(expected), gaps
    )


def n15_matrix_cells(inputs: Inputs) -> dict:
    ran = inputs.evidence.get('matrix_cells', set())
    cells = [
        *(
            row['cell']
            for path in (ROUTE_ROLE_FILE, FOREIGN_ID_FILE)
            for row in load_rows(path)
        ),
        *(
            row['cell']
            for table in state_targets.active_tables()
            for row in state_targets.load_rows(table)
        ),
    ]
    gaps = [f'{cell}: never run' for cell in cells if cell not in ran]
    return _proof(
        'N15', 'Every cell of the matrices proven', len(cells), gaps,
        'the state and permission tables, with the contest actions',
    )  # fmt: skip


def n16_result_book(inputs: Inputs) -> dict:
    total, gaps = book_gaps(book_dir())
    return _proof(
        'N16', 'No case of the cross product missing', total, gaps,
        'crossing (T1–T5): every case of the generator in the result book '
        'named by TOURNAMENT_RESULT_BOOK_DIR, total checksums as kept',
    )  # fmt: skip


def n17_texts(inputs: Inputs) -> dict:
    total, gaps = translation_gaps()
    return _proof(
        'N17', 'Texts translated', total, gaps,
        'catalog only; English leftovers on pages (page walk) not measured '
        'yet',
    )  # fmt: skip


def n18_docs(inputs: Inputs) -> dict:
    inventory = inputs.inventory
    text = doc_text()
    items = [
        f'setting {c}'
        for c in inventory['tables']['tournaments']['columns']
        if c not in TECHNICAL_COLUMNS
    ]
    items += [
        f'setting {k}'
        for k in inventory['settings_keys']
        if not k.startswith('builder_')
    ]
    items += [f'command {c}' for c in inventory['commands']]
    items += [f'permission {p}' for p in inventory['permissions']]
    gaps = [item for item in items if item.split(' ', 1)[1] not in text]
    return _proof(
        'N18', 'Setting, command, permission documented', len(items), gaps,
        'matched by key in the documentation source',
    )  # fmt: skip


CHECKS = (
    n1_routes,
    n2_functions,
    n3_branches,
    n4_template_blocks,
    n5_signals,
    n6_notifications,
    n7_audit_actions,
    n8_state_values,
    n9_settings,
    n10_form_rules,
    n11_tables,
    n12_unique_constraints,
    n13_commands,
    n14_time_and_chance,
    n15_matrix_cells,
    n16_result_book,
    n17_texts,
    n18_docs,
)
