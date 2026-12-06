"""
byceps.services.tournament.dbmodels
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:Copyright: 2014-2026 Jochen Kupperschmidt
:License: Revised BSD (see `LICENSE` file for details)
"""

# Every module is imported here so that all models are registered
# with SQLAlchemy as soon as this package is imported.
from .logo import (
    _UploadedAssetMixin,
    DbTournamentTeamLogoAsset,
    DbTournamentLogoAsset,
    DbTournamentSponsorLogoAsset,
)
from .category import DbTournamentCategory
from .coin import (
    DbTournamentCoinSettings,
    DbTournamentTicketCategoryCoinSettings,
    DbTournamentCoinLedgerEntry,
)
from .rule_template import DbTournamentRuleTemplate
from .tournament import (
    DbTournamentPrize,
    DbTournament,
    DbTournamentAdmin,
)
from .stage import DbTournamentStage
from .participant import (
    DbTournamentParticipant,
    DbTournamentTeamMember,
    DbTournamentRegistration,
)
from .match import (
    DbTournamentMatch,
    DbTournamentMatchSlot,
    DbTournamentMatchResult,
    DbTournamentMatchChatMessage,
    DbTournamentResultReportReceipt,
)
from .audit import (
    DbTournamentAuditLog,
    DbTournamentApiRequestMetric,
)


__all__ = [
    'DbTournament',
    'DbTournamentAdmin',
    'DbTournamentApiRequestMetric',
    'DbTournamentAuditLog',
    'DbTournamentCategory',
    'DbTournamentCoinLedgerEntry',
    'DbTournamentCoinSettings',
    'DbTournamentLogoAsset',
    'DbTournamentMatch',
    'DbTournamentMatchChatMessage',
    'DbTournamentMatchResult',
    'DbTournamentMatchSlot',
    'DbTournamentParticipant',
    'DbTournamentPrize',
    'DbTournamentRegistration',
    'DbTournamentResultReportReceipt',
    'DbTournamentRuleTemplate',
    'DbTournamentSponsorLogoAsset',
    'DbTournamentStage',
    'DbTournamentTeamLogoAsset',
    'DbTournamentTeamMember',
    'DbTournamentTicketCategoryCoinSettings',
    '_UploadedAssetMixin',
]
