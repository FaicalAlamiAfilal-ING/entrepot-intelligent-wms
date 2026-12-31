"""
Use Case: Generate Bidons (after validation)

Reception Workflow - Phase 4

Flow:
1. Mark bidons as ready for weighing
2. Generate QR codes with bidon ID + BC reference
3. Update status to PENDING_WEIGHING
4. Create preliminary BL summary report
"""

from datetime import datetime
from typing import List

from src.application.services.commande_progress import refresh_commande
from src.shared.constants import BidonStatus
from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.shared.exceptions import NotFoundError


class GenerateBidonsUseCase:
    """Generate bidon records and QR codes"""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        commande_repo: CommandeRepository,
        event_bus: EventBus
    ):
        """Initialize use case with dependencies"""
        self.bidon_repo = bidon_repo
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(self, commande_id: str) -> dict:
        """
        Generate and finalize bidon records
        
        Args:
            commande_id: Commande ID
            
        Returns:
            dict with generation_status and summary
        """
        # Get commande
        commande = self.commande_repo.get_by_id(commande_id)
        if not commande:
            raise NotFoundError(f"Commande {commande_id} introuvable")
        
        # Get bidons
        bidons = self.bidon_repo.find_by_commande(commande_id)
        if not bidons:
            raise NotFoundError(f"Aucun bidon pour la commande {commande_id}")
        
        # Update status and generate QR codes
        qr_codes_generated = []
        for bidon in bidons:
            # Never touch a bidon that is already weighed
            if not bidon.is_weighed:
                self.bidon_repo.update_status(bidon.bidon_id, BidonStatus.PENDING_WEIGHING)
            
            # Generate QR code data
            qr_data = {
                "bidon_id": bidon.bidon_id,
                "commande_id": commande_id,
                "declared_weight": bidon.poids_declare_kg,
                "sequence": bidon.sequence
            }
            qr_codes_generated.append(qr_data)
        
        # Update commande status
        refresh_commande(self.commande_repo, self.bidon_repo, commande_id)
        
        # Publish event
        from src.domain.events.all_events import QRCodesGeneratedEvent
        event = QRCodesGeneratedEvent(
            commande_id=commande_id,
            bidons_count=len(bidons),
            qr_codes_path=None,
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            "commande_id": commande_id,
            "status": "ready_for_weighing",
            "bidon_count": len(bidons),
            "qr_codes_generated": len(qr_codes_generated),
            "next_step": "weighing",
            "expected_bidons": commande.quantity_expected_bidons,
            "actual_bidons": len(bidons)
        }
