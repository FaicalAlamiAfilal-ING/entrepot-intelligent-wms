"""
Use Case: Validate BL

Reception Workflow - Phase 3

Flow:
1. Check BL delivery date vs desired date (tolerance: -3 to +1 day)
2. Check total weight matches expected
3. Create DocumentsValidatedEvent if OK
"""

from datetime import datetime, timedelta
from typing import Optional

from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.infrastructure.bl_validator import BLValidator
from src.shared.constants import DAYS_EARLY_TOLERANCE, DAYS_LATE_TOLERANCE
from src.shared.exceptions import ValidationError, NotFoundError


class ValidateBLUseCase:
    """Validate BL against desired date and quantity"""
    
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

    def validate_payload(
        self,
        commande_id: str,
        bl_date: datetime,
        bidons_data: list
    ) -> dict:
        """
        Validate input data (Dry Run) before actual upload
        Returns rich status for frontend display
        """
        commande = self.commande_repo.get_by_id(commande_id)
        if not commande:
            raise NotFoundError(f"Commande {commande_id} introuvable")
        
        desired_date = commande.date_souhaitee or datetime.now()
        
        # Delegate to BLValidator for rich color-coded results
        validation = BLValidator.full_validation(
            bc_desired_date=desired_date,
            bc_expected_count=commande.quantity_expected_bidons,
            bl_actual_date=bl_date,
            bl_actual_count=len(bidons_data) if bidons_data else 0
        )
        
        return validation
    
    def execute(
        self,
        commande_id: str,
        bl_date: datetime,
        desired_date: Optional[datetime] = None
    ) -> dict:
        """
        Validate BL against business rules
        
        Args:
            commande_id: Commande ID
            bl_date: Actual delivery date from BL
            desired_date: Expected delivery date from BC
            
        Returns:
            dict with validation_status, warnings
        """
        # Get commande
        commande = self.commande_repo.get_by_id(commande_id)
        if not commande:
            raise NotFoundError(f"Commande {commande_id} introuvable")
        
        # Get bidons for this commande
        bidons = self.bidon_repo.find_by_commande(commande_id)
        if not bidons:
            raise ValidationError(f"Aucun bidon pour la commande {commande_id}")
        
        # Validate count
        if len(bidons) != commande.quantity_expected_bidons:
            raise ValidationError(
                f"Nombre de bidons différent : {commande.quantity_expected_bidons} prévus, "
                f"{len(bidons)} reçus"
            )
        
        # Validate date if provided
        warnings = []
        if desired_date:
            days_diff = (bl_date.date() - desired_date.date()).days
            
            if days_diff < -DAYS_EARLY_TOLERANCE:
                warnings.append(f"Livraison trop en avance : {abs(days_diff)} jours avant la date souhaitée")
            elif days_diff > DAYS_LATE_TOLERANCE:
                warnings.append(f"Livraison trop en retard : {days_diff} jours après la date souhaitée")
        
        # Publish event
        from src.domain.events.all_events import DocumentsValidatedEvent
        event = DocumentsValidatedEvent(
            commande_id=commande_id,
            bc_reference=commande.bc_reference,
            bl_reference=commande.bl_reference or bidons[0].bl_id,
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            "commande_id": commande_id,
            "validation_status": "valid" if not warnings else "valid_with_warnings",
            "bidon_count": len(bidons),
            "warnings": warnings,
            "ready_for_weighing": True
        }
