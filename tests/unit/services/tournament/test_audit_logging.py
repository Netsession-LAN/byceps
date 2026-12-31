"""
Every audited action also goes to the server log (without its payload,
which may contain comments or personal data), and is named where it is
written.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

import ast
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from byceps.services import tournament
from byceps.services.tournament import service_helpers
from byceps.services.tournament.models import AuditObject


def test_audited_action_is_logged_without_payload():
    log = MagicMock()
    object_id, actor_id = uuid4(), uuid4()

    with (
        patch.object(service_helpers, 'db'),
        patch.object(service_helpers, 'log', log),
    ):
        service_helpers.append_audit_log(
            actor_user_id=actor_id,
            subject=AuditObject(object_type='match', object_id=object_id),
            action='result_deleted_by_admin',
            payload={'comment': 'private remark'},
            created_at=datetime.utcnow(),
        )

    log.info.assert_called_once_with(
        'tournament.audit',
        action='result_deleted_by_admin',
        object_type='match',
        object_id=str(object_id),
        actor_user_id=str(actor_id),
    )


def test_every_audited_action_is_spelled_out():
    """Each call names its action as a literal – or passes on a parameter
    of its function, whose callers name it – so every action of the
    audit log can be found in the code by its name."""
    package_dir = Path(tournament.__file__).parent
    computed = [
        f'{path.relative_to(package_dir)}:{call.lineno}'
        for path in sorted(package_dir.rglob('*.py'))
        for function, call in _audit_log_calls(path)
        if not _names_action(call, function)
    ]

    assert not computed, computed


def _audit_log_calls(path: Path) -> list[tuple[ast.AST, ast.Call]]:
    tree = ast.parse(path.read_text(encoding='utf-8'))
    return [
        (function, node)
        for function in ast.walk(tree)
        if isinstance(function, ast.FunctionDef)
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and getattr(node.func, 'id', getattr(node.func, 'attr', None))
        == 'append_audit_log'
    ]


def _names_action(call: ast.Call, function: ast.FunctionDef) -> bool:
    parameters = {arg.arg for arg in function.args.args} | {
        arg.arg for arg in function.args.kwonlyargs
    }
    return any(
        keyword.arg == 'action'
        and (
            (
                isinstance(keyword.value, ast.Constant)
                and isinstance(keyword.value.value, str)
            )
            or (
                isinstance(keyword.value, ast.Name)
                and keyword.value.id in parameters
            )
        )
        for keyword in call.keywords
    )
