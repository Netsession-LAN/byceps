"""
byceps.services.tournament.forms
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

from ._common import (
    SLUG_REGEX,
    TEAM_ONLY_REGISTRATION_MODES,
    PARTICIPANT_LIMIT_CHOICES,
    SUBSTITUTE_COUNT_CHOICES,
)
from .tournament import (
    TournamentForm,
    TournamentCategoryForm,
    TournamentRuleTemplateForm,
    TournamentPrizeForm,
)
from .wizard import (
    TournamentWizardFormatForm,
    TournamentWizardDetailsForm,
    TournamentWizardScheduleForm,
)
from .coin import (
    CoinSettingsForm,
    CoinAdjustmentForm,
)
from .logo import (
    ManagedLogoUploadForm,
    ManagedLogoLabelForm,
    SponsorLogoUploadForm,
    SponsorLogoForm,
)
from .stage import (
    FFA_MAX_PLAYERS_PER_MATCH_CHOICES,
    StageForm,
    StageBuilderMainForm,
    StageBuilderPreliminaryForm,
    StageBuilderTimingForm,
)
from .team import (
    TeamCreationForm,
    TeamJoinForm,
    TeamMemberAddForm,
    AdminTeamCreateForm,
    AdminTeamMemberAddForm,
)
from .participant import (
    PARTICIPANT_DISQUALIFY_REASON_CODE_CHOICES,
    AdminParticipantAddForm,
    ParticipantStatusForm,
    ParticipantSeedForm,
    ParticipantDisqualifyForm,
)
from .match import (
    MATCH_DISPUTE_REASON_CODE_CHOICES,
    MatchResultForm,
    MatchScoreReportForm,
    MatchChatMessageForm,
    MatchScheduleForm,
    MatchDisputeForm,
    MatchWalkoverForm,
)


__all__ = [
    'AdminParticipantAddForm',
    'AdminTeamCreateForm',
    'AdminTeamMemberAddForm',
    'CoinAdjustmentForm',
    'CoinSettingsForm',
    'FFA_MAX_PLAYERS_PER_MATCH_CHOICES',
    'MATCH_DISPUTE_REASON_CODE_CHOICES',
    'ManagedLogoLabelForm',
    'ManagedLogoUploadForm',
    'MatchChatMessageForm',
    'MatchDisputeForm',
    'MatchResultForm',
    'MatchScheduleForm',
    'MatchScoreReportForm',
    'MatchWalkoverForm',
    'PARTICIPANT_DISQUALIFY_REASON_CODE_CHOICES',
    'PARTICIPANT_LIMIT_CHOICES',
    'ParticipantDisqualifyForm',
    'ParticipantSeedForm',
    'ParticipantStatusForm',
    'SLUG_REGEX',
    'SUBSTITUTE_COUNT_CHOICES',
    'SponsorLogoForm',
    'SponsorLogoUploadForm',
    'StageBuilderMainForm',
    'StageBuilderPreliminaryForm',
    'StageBuilderTimingForm',
    'StageForm',
    'TEAM_ONLY_REGISTRATION_MODES',
    'TeamCreationForm',
    'TeamJoinForm',
    'TeamMemberAddForm',
    'TournamentCategoryForm',
    'TournamentForm',
    'TournamentPrizeForm',
    'TournamentRuleTemplateForm',
    'TournamentWizardDetailsForm',
    'TournamentWizardFormatForm',
    'TournamentWizardScheduleForm',
]
