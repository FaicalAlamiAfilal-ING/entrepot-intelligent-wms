"""
Use Case: Propose Conformity

Weighing Workflow - Phase 2

Flow:
1. System checks if weight within ±2.5% tolerance
2. Creates Proposal with 3 choices:
   A = Accept (CONFORMING)
   B = Reject (NON-CONFORMING)
   C = Override (with comment)
3. Operator must confirm choice
"""

from datetime import datetime
from uuid import uuid4

from src.domain.entities.bidon import Bidon
from src.domain.entities.proposal import Proposal
from src.shared.constants import BidonStatus, ProposalType, ProposalStatus
from src.domain.services.conformity_checker import ConformityChecker
from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.proposal_repository import ProposalRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.shared.exceptions import NotFoundError, InvalidStatusError


class ProposeConformityUseCase:
    """Propose conformity status and create decision proposal"""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        proposal_repo: ProposalRepository,
        event_bus: EventBus
    ):
        """Initialize use case with dependencies"""
        self.bidon_repo = bidon_repo
        self.proposal_repo = proposal_repo
        self.event_bus = event_bus
    
    def execute(self, bidon_id: str) -> dict:
        """
        Check conformity and create proposal for operator
        
        Args:
            bidon_id: Bidon to check
            
        Returns:
            dict with proposal_id, proposed_status, choices
        """
        # Get bidon
        bidon = self.bidon_repo.get_by_id(bidon_id)
        if not bidon:
            raise NotFoundError(f"Bidon {bidon_id} introuvable")
        
        # Check status
        if bidon.poids_reel_kg is None:
            raise InvalidStatusError(f"Le bidon {bidon_id} n'est pas encore pesé")
        
        # Check conformity using domain service
        check = ConformityChecker.check(
            poids_reel=bidon.poids_reel_kg, poids_declare=bidon.poids_declare_kg
        )
        proposed_status = check["status"]  # CONFORMING or NON_CONFORMING
        
        # Create proposal with 3 choices
        proposal_id = f"PROP-{uuid4().hex[:8].upper()}"
        proposal = Proposal(
            proposal_id=proposal_id,
            proposal_type=ProposalType.WEIGHING_CONFORMITY,
            context={
                "bidon_id": bidon_id,
                "commande_id": bidon.cmd_id,
                "proposed_status": proposed_status
            },
            description=f"Bidon {bidon_id} : {bidon.poids_reel_kg} kg"
        )
        
        # Persist
        self.proposal_repo.save(proposal)
        
        # Publish event
        from src.domain.events.all_events import WeighingProposalCreatedEvent
        event = WeighingProposalCreatedEvent(
            proposal_id=proposal_id,
            bidon_id=bidon_id,
            proposed_status=proposed_status,
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            "proposal_id": proposal_id,
            "bidon_id": bidon_id,
            "proposed_status": proposed_status,
            "weight_kg": bidon.poids_reel_kg,
            "declared_weight_kg": bidon.poids_declare_kg,
            "tolerance_percent": 2.5,
            "choices": [
                {"code": "A", "label": "Accepter", "description": "Garder le résultat de la balance"},
                {"code": "B", "label": "Refuser", "description": "Déclarer le bidon non conforme"},
                {"code": "C", "label": "Accepter quand même", "description": "Déclarer conforme avec un commentaire (20 caractères minimum)"}
            ],
            "awaiting_operator": True
        }
