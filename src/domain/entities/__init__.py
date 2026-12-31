"""Domain entities"""

from src.domain.entities.bidon import Bidon
from src.domain.entities.commande import Commande
from src.domain.entities.zone import Zone
from src.domain.entities.operator import Operator
from src.domain.entities.proposal import Proposal
from src.domain.entities.alert import Alert
from src.domain.entities.kanban import Kanban

# Aliases for backward compatibility with tests
BidonModel = Bidon
CommandeModel = Commande
ZoneModel = Zone

__all__ = [
    "Bidon",
    "BidonModel",
    "Commande", 
    "CommandeModel",
    "Zone",
    "ZoneModel",
    "Operator",
    "Proposal",
]