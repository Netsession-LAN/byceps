"""
byceps.services.tournament.blueprints.site.presentation_helpers
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from datetime import timedelta

from flask_babel import format_datetime


def select_builder_stage_section(
    sections: list[dict], requested_key: str | None
) -> dict | None:
    if not sections:
        return None

    if requested_key:
        for section in sections:
            if section['key'] == requested_key:
                return section

    return sections[0]


def combine_stage_section_title(
    stage_title: str, subsection_title: str | None
) -> str:
    if subsection_title:
        return f'{stage_title} - {subsection_title}'
    return stage_title


def _build_round_time_range_label(
    matches,
    stage_duration_minutes_by_id,
) -> str | None:
    starts_at = []
    ends_at = []

    for match in matches:
        if match.scheduled_at is None:
            continue

        starts_at.append(match.scheduled_at)
        stage_duration_minutes = stage_duration_minutes_by_id.get(
            match.stage_id
        )
        end_at = (
            match.scheduled_at + timedelta(minutes=stage_duration_minutes)
            if stage_duration_minutes is not None
            else match.scheduled_at
        )
        ends_at.append(end_at)

    if not starts_at:
        return None

    round_starts_at = min(starts_at)
    round_ends_at = max(ends_at) if ends_at else round_starts_at

    starts_label = format_datetime(round_starts_at, 'EEEE, HH:mm')
    if format_datetime(round_ends_at, 'yyyy-MM-dd') == format_datetime(
        round_starts_at, 'yyyy-MM-dd'
    ):
        # The day once: "Saturday, 18:00 - 19:00".
        return f'{starts_label} - {format_datetime(round_ends_at, "HH:mm")}'
    return f'{starts_label} - {format_datetime(round_ends_at, "EEEE, HH:mm")}'


def get_stage_duration_minutes(stage) -> int | None:
    if stage is None:
        return None

    raw_duration = (stage.settings or {}).get('match_duration_minutes')
    return _parse_positive_minutes(raw_duration)


def _parse_positive_minutes(raw_duration) -> int | None:
    if isinstance(raw_duration, str) and raw_duration.isdigit():
        raw_duration = int(raw_duration)
    if isinstance(raw_duration, int) and raw_duration > 0:
        return raw_duration

    return None
