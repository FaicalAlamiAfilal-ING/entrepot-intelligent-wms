"""
Use Case: Confirm Weighing

Weighing Workflow - Phase 3

Flow:
1. Operator selects choice (A/B/C)
2. If C (override), provide comment ≥20 chars
3. Update bidon status based on choice
4. Update commande status if needed
5. Publish event
"""

from datetime import datetime
from uuid import uuid4

from src.application.services.commande_progress import refresh_commande
from src.shared.constants import BidonStatus, ProposalType
from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.proposal_repository import ProposalRepository
from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.shared.exceptions import NotFoundError, InvalidStatusError, ValidationError


class ConfirmWeighingUseCase:
    """Operator confirms conformity decision"""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        proposal_repo: ProposalRepository,
        commande_repo: CommandeRepository,
        event_bus: EventBus
    ):
        """Initialize use case with dependencies"""
        self.bidon_repo = bidon_repo
        self.proposal_repo = proposal_repo
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(
        self,
        proposal_id: str,
        operator_choice: str,  # A, B, or C
        override_comment: str = None,
        operator_id: str = "SYSTEM"
    ) -> dict:
        """
        Operator confirms weighing decision
        
        Args:
            proposal_id: Proposal to confirm
            operator_choice: A (Accept), B (Reject), C (Override)
            override_comment: Required if choice=C, must be ≥20 chars
            
        Returns:
            dict with updated bidon status, commande status
        """
        if operator_choice not in ("A", "B", "C"):
            raise ValidationError(f"Choix inconnu : {operator_choice} (A, B ou C)")
        comment = (override_comment or "").strip()
        if operator_choice == "C" and len(comment) < 20:
            raise ValidationError("Une décision manuelle demande un commentaire d'au moins 20 caractères")
        
        proposal = self.proposal_repo.get_by_id(proposal_id)
        if not proposal or proposal.proposal_type != ProposalType.WEIGHING_CONFORMITY:
            raise NotFoundError(f"Proposition {proposal_id} introuvable")
        
        bidon = self.bidon_repo.get_by_id(proposal.context.get("bidon_id"))
        if not bidon:
            raise NotFoundError("Le bidon de cette proposition est introuvable")
        
        # Une proposition ne peut être traitée qu'une fois
        proposal.confirm(operator_id)
        proposal.operator_choice, proposal.comment = operator_choice, comment or None
        
        if operator_choice == "A":
            bidon.confirm_weighing_result(operator_id)
            decision_label = "Résultat de la balance accepté"
        elif operator_choice == "B":
            bidon.confirm_weighing_result(
                operator_id, "non_conforming", comment if len(comment) >= 20
                else "Refusé par l'opérateur lors du contrôle"
            )
            decision_label = "Bidon refusé"
        else:
            bidon.confirm_weighing_result(operator_id, "conforming", comment)
            decision_label = "Bidon accepté manuellement"
        
        self.bidon_repo.save(bidon)
        self.proposal_repo.save(proposal)
        commande = refresh_commande(self.commande_repo, self.bidon_repo, bidon.cmd_id)
        
        # Publish event
        from src.domain.events.all_events import WeighingConfirmedEvent
        bidons = self.bidon_repo.find_by_commande(bidon.cmd_id)
        conformes = sum(1 for b in bidons if b.is_weighed and b.is_conforme)
        self.event_bus.publish(WeighingConfirmedEvent(
            commande_id=bidon.cmd_id,
            operator_id=operator_id,
            total_bidons=len(bidons),
            conformes_count=conformes,
            non_conformes_count=sum(1 for b in bidons if b.is_weighed) - conformes,
            timestamp=datetime.now()
        ))
        
        return {
            "proposal_id": proposal_id,
            "bidon_id": bidon.bidon_id,
            "operator_choice": operator_choice,
            "decision": decision_label,
            "final_status": bidon.statut.value,
            "commande_id": bidon.cmd_id,
            "commande_status": commande.statut.value if commande else None
        }