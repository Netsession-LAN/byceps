"""
byceps.services.tournament.signals
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Signals of the tournament system.

Optional parts (e.g. notifications) connect to them. The signals are sent
synchronously, inside the database transaction of the action and before
it is committed – unless the name says otherwise (`…-committed`) –, so
that receivers can add rows to the same transaction.

The senders pass the affected database objects as keyword arguments;
receivers must not commit.

:Copyright: 2025-2026 Kevin Lehmann
:License: Revised BSD (see `LICENSE` file for details)
"""

from blinker import Namespace


tournament_signals = Namespace()


# tournament (kwargs: `db_tournament`, `initiator_id`)
tournament_published = tournament_signals.signal('tournament-published')
tournament_closed = tournament_signals.signal('tournament-closed')
tournament_canceled = tournament_signals.signal('tournament-canceled')

# After the commit (kwargs: `db_tournament`).
tournament_published_committed = tournament_signals.signal(
    'tournament-published-committed'
)
tournament_updated_committed = tournament_signals.signal(
    'tournament-updated-committed'
)

# Before the tournament row is deleted; receivers delete their rows that
# reference it (kwargs: `tournament_id`).
tournament_deleting = tournament_signals.signal('tournament-deleting')

# stage (kwargs: `party_id`, `tournament_id`, `stage_id`, `stage_name`)
stage_started = tournament_signals.signal('stage-started')
# kwargs: `party_id`, `tournament_id`, `stage_id`, `match_ids`
stage_generated = tournament_signals.signal('stage-generated')
# kwargs: `party_id`, `tournament_id`, `stage_id`, `correlation_id`
stage_completed = tournament_signals.signal('stage-completed')
# After the commit of the action that completed the stage (kwargs as
# `stage_completed`, see `stage_completion`). Receivers run in a
# transaction of their own and commit it themselves.
stage_completed_committed = tournament_signals.signal(
    'stage-completed-committed'
)

# participant
# kwargs: `tournament_id`, `user_id`, `participant_id`, `occurred_at`
participant_registered = tournament_signals.signal('participant-registered')
# kwargs: `tournament_id`, `db_participant`, `reason_code`, `occurred_at`
participant_disqualified = tournament_signals.signal('participant-disqualified')
# kwargs: `tournament_id`, `participant_id`, `initiator_id`, `reason_code`,
# `occurred_at`
participant_removed = tournament_signals.signal('participant-removed')

# match (kwargs: `db_match`, …)
match_ready = tournament_signals.signal('match-ready')
flatout2_match_host_assigned = tournament_signals.signal(
    'flatout2-match-host-assigned'
)
# … `stage`, `actor_user_id`
match_result_reported = tournament_signals.signal('match-result-reported')
# … `stage`, `sides`, `report`
match_completed = tournament_signals.signal('match-completed')
# … `actor_user_id`, `body`
match_chat_message_posted = tournament_signals.signal(
    'match-chat-message-posted'
)
# … `actor_user_id`, `scheduled_at`
match_rescheduled = tournament_signals.signal('match-rescheduled')
# … `actor_user_id`, `reason_code`
match_disputed = tournament_signals.signal('match-disputed')
