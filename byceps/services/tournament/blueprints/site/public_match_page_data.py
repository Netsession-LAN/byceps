"""
byceps.services.tournament.blueprints.site.public_match_page_data
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Data loading shared by the public bracket, match list and preliminaries
pages.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from __future__ import annotations

from flask import g

from byceps.services.tournament.double_grand_final import (
    get_match_results,
)
from byceps.services.tournament.match_queries import get_match_slots
from byceps.services.user import user_service

from .common import get_participants_for_tournament_indexed_by_id
from .match_helpers import (
    build_match_labels,
    build_skipped_double_grand_final_match_ids,
)
from .match_render_data import MatchRenderData
from .slot_score_parsing import build_slot_scores_by_match_id


def index_stages_by_id(stages) -> dict:
    return {stage.id: stage for stage in stages}


def load_match_slots_and_results(matches):
    slots_by_match_id = get_match_slots({match.id for match in matches})
    results_by_match_id = get_match_results({match.id for match in matches})
    return slots_by_match_id, results_by_match_id


def load_match_participants_and_users(slots_by_match_id):
    participants_by_id = get_participants_for_tournament_indexed_by_id(
        g.party.id,
        {
            slot.participant_id
            for slots in slots_by_match_id.values()
            for slot in slots
            if slot.participant_id
        },
    )
    participant_user_ids = {
        participant.user_id
        for participant in participants_by_id.values()
        if participant.user_id is not None
    }
    users_by_id = user_service.get_users_indexed_by_id(
        participant_user_ids,
        include_avatars=True,
    )
    return participants_by_id, users_by_id


def load_match_render_data(matches, stages_by_id) -> MatchRenderData:
    """Load slots, results, participants and users of the matches and
    derive scores, labels and skipped grand finals from them.
    """
    slots_by_match_id, results_by_match_id = load_match_slots_and_results(
        matches
    )
    participants_by_id, users_by_id = load_match_participants_and_users(
        slots_by_match_id
    )
    return MatchRenderData(
        slots_by_match_id=slots_by_match_id,
        results_by_match_id=results_by_match_id,
        participants_by_id=participants_by_id,
        users_by_id=users_by_id,
        slot_scores_by_match_id=build_slot_scores_by_match_id(
            matches, slots_by_match_id, results_by_match_id
        ),
        match_labels_by_id=build_match_labels(
            matches, slots_by_match_id, stages_by_id
        ),
        skipped_match_ids=build_skipped_double_grand_final_match_ids(
            matches, slots_by_match_id, results_by_match_id, stages_by_id
        ),
        stages_by_id=stages_by_id,
    )
