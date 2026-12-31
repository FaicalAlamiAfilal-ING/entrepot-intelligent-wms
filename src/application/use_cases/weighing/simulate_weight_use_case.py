"""
Use Case: Simulate Weight

Weighing Workflow - Phase 1

Flow:
1. Operator scans bidon or enters bidon_id
2. System gets weight from scale (or simulator)
3. Record weight in bidon
4. Move to conformity check
"""

from datetime import datetime
from src.application.services.commande_progress import refresh_commande
from src.shared.constants import BidonStatus
from src.domain.value_objects.tolerance import Tolerance
from src.domain.repositories.bidon_repository import BidonRepository
from src.infrastructure.event_handlers.event_bus import EventBus
from src.shared.exceptions import NotFoundError, InvalidStatusError


class SimulateWeightUseCase:
    """Record bidon weight from scale"""
    
    def __init__(
        self,
        bidon_repo: BidonRepository,
        event_bus: EventBus,
        commande_repo=None
    ):
        """Initialize use case with dependencies"""
        self.bidon_repo = bidon_repo
        self.event_bus = event_bus
        self.commande_repo = commande_repo
    
    def execute(self, bidon_id: str, weight_kg: float) -> dict:
        """
        Record weight measurement for bidon
        
        Args:
            bidon_id: Bidon to weigh
            weight_kg: Measured weight in kg
            
        Returns:
            dict with bidon_id, weight, and conformity status
        """
        # Get bidon
        bidon = self.bidon_repo.get_by_id(bidon_id)
        if not bidon:
            raise NotFoundError(f"Bidon {bidon_id} introuvable")
        
        # Check status
        if bidon.statut != BidonStatus.PENDING_WEIGHING:
            raise InvalidStatusError(
                f"Le bidon {bidon_id} est déjà pesé (statut : {bidon.statut.value})"
            )
        
        # Record weight with tolerance check (domain logic in entity)
        tolerance = Tolerance(percent=2.5, reference_weight=bidon.poids_declare_kg)
        conformity_status = bidon.weigh(weight_kg, tolerance)
        
        # Persist
        self.bidon_repo.save(bidon)
        if self.commande_repo:
            refresh_commande(self.commande_repo, self.bidon_repo, bidon.cmd_id)
        
        # Publish event
        from src.domain.events.all_events import BidonWeighedEvent
        event = BidonWeighedEvent(
            bidon_id=bidon_id,
            commande_id=bidon.cmd_id,
            poids_reel=weight_kg,
            offset_kg=bidon.offset_kg or 0,
            timestamp=datetime.now()
        )
        self.event_bus.publish(event)
        
        return {
            "bidon_id": bidon_id,
            "weight_kg": weight_kg,
            "declared_weight_kg": bidon.poids_declare_kg,
            "offset_kg": bidon.offset_kg,
            "offset_percent": bidon.offset_percent,
            "conformity_status": conformity_status.value,
            "conformity_source": bidon.conformity_source,
            "status": "weighed",
            "pesee_timestamp": bidon.date_pesee.isoformat() if bidon.date_pesee else None,
            "next_step": "conformity_check"
        }

