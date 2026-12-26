"""
byceps.services.tournament.stage_settings_merge
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Saving the stage form must only replace what the form edits. Settings set
by the stage builder (`builder_*`), the FlatOut 2 setup (`flatout2_*`),
qualification modes and other keys the form does not show are kept.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from typing import Any


# Settings edited by the stage form (absent from the form = cleared).
FORM_SETTING_KEYS = frozenset(
    [
        'round_count',
        'grand_final',
        'include_consolation_final',
        'swiss_threshold',
        'max_players_per_match',
        'group_size',
        'placement_points_rules',
        'points_per_kill',
        'match_duration_minutes',
        'max_matches_per_round',
        'break_between_rounds_minutes',
        'result_report_mode',
        'accept_report_after_deadline',
        'completed_result_contestable',
    ]
)

# Changes of these change the bracket itself; matches must be regenerated.
# So does a change of the participant source.
STRUCTURAL_SETTING_KEYS = frozenset(
    [
        'round_count',
        'grand_final',
        'include_consolation_final',
        'swiss_threshold',
        'max_players_per_match',
        'group_size',
    ]
)

# Values of structural settings that are the same as an unset setting.
_STRUCTURAL_SETTING_DEFAULTS = {
    'grand_final': 'single',
    'include_consolation_final': True,
}


def merge_stage_settings(
    existing: dict[str, Any] | None,
    form_settings: dict[str, Any],
    *,
    type_changed: bool,
) -> dict[str, Any]:
    merged = {
        key: value
        for key, value in (existing or {}).items()
        if key not in FORM_SETTING_KEYS
        and not (type_changed and key.startswith('flatout2_'))
    }
    merged.update(form_settings)
    return merged


def is_structural_change(
    existing: dict[str, Any] | None,
    merged: dict[str, Any],
    *,
    type_changed: bool,
) -> bool:
    existing = existing or {}
    return (
        type_changed
        or any(
            _structural_value(existing, key) != _structural_value(merged, key)
            for key in STRUCTURAL_SETTING_KEYS
        )
        or _participant_source(existing) != _participant_source(merged)
    )


def _participant_source(settings: dict[str, Any]) -> tuple[Any, ...]:
    """Return where the participants of the stage come from: the
    tournament, or the qualifiers of earlier stages."""
    mode = settings.get('participant_source_mode') or 'tournament'
    if mode != 'stage_qualifiers':
        return (mode,)

    return (
        mode,
        [
            str(stage_id)
            for stage_id in settings.get('qualifier_source_stage_ids') or []
        ],
        settings.get('qualifier_top_n'),
        settings.get('qualifier_selection_mode') or 'per_stage',
    )


def _structural_value(settings: dict[str, Any], key: str) -> Any:
    return settings.get(key, _STRUCTURAL_SETTING_DEFAULTS.get(key))
