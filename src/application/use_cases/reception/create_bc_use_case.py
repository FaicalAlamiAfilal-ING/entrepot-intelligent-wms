"""
Use Case: Create BC (Bon de Commande)

Reception Workflow - Phase 1

Flow:
1. Operator inputs: kilos needed, desired delivery date
2. System calculates: bidons count = kilos / 30, rounded up to whole bidons
3. Create Commande (BC)
4. Publish BCCreatedEvent
"""

from datetime import datetime
from uuid import uuid4

from src.domain.entities.commande import Commande
from src.shared.constants import DEFAULT_BIDON_WEIGHT_KG
from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.domain.services.fifo_selector import FIFOSelector
from src.shared.exceptions import ValidationError


class CreateBCUseCase:
    """Create purchase order (BC - Bon de Commande)"""
    
    def __init__(
        self,
        commande_repo: CommandeRepository,
        event_bus: EventBus
    ):
        """Initialize use case with dependencies"""
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(
        self,
        bc_reference: str,
        quantity_expected_kg: float,
        desired_date: datetime = None
    ) -> dict:
        """
        Create a new BC (purchase order)
        
        Args:
            bc_reference: Unique BC identifier (e.g., "BC-2025-00001")
            quantity_expected_kg: Total kilos to order
            desired_date: Expected delivery date
            
        Returns:
            dict with commande_id and created status
            
        Raises:
            ValidationError: If quantity invalid
        """
        if quantity_expected_kg <= 0:
            raise ValidationError("La quantité doit être positive")
        
        # Whole bidons of 30 kg, rounded up: 200 kg -> 7 bidons (210 kg)
        quantity_bidons = FIFOSelector.bidons_needed(quantity_expected_kg)
        ordered_kg = quantity_bidons * DEFAULT_BIDON_WEIGHT_KG
        
        # Create commande entity
        cmd_id = f"CMD-{uuid4().hex[:8].upper()}"
        
        commande = Commande(
            commande_id=cmd_id,
            bc_reference=bc_reference,
            qty_expected=quantity_bidons,
            operator_id="System",
            quantity_expected_kg=ordered_kg,
            date_souhaitee=desired_date
        )
        
        # Persist
        saved = self.commande_repo.save(commande)
        
        # Publish event
        from src.domain.events.all_events import BCCreatedEvent
        event = BCCreatedEvent(
            commande_id=cmd_id,
            bc_reference=bc_reference,
            quantity_kg=ordered_kg,
            bidons_count=quantity_bidons,
            date_souhaitee=desired_date.strftime("%Y-%m-%d") if desired_date else None,
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            "commande_id": saved.commande_id,
            "bc_reference": saved.bc_reference,
            "quantity_expected_bidons": saved.qty_expected,
            "quantity_expected_kg": saved.quantity_expected_kg,
            "quantity_requested_kg": quantity_expected_kg,
            "status": "created"
        }
