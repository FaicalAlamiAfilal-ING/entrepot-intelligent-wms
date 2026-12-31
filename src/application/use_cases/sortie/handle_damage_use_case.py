"""
Use Case: Handle Damage

Sortie Workflow - Phase 4

Flow:
1. Operator reports damaged bidon
2. Mark bidon as DAMAGED, free its place
3. Update zone occupancy and order
4. Publish event
"""

from src.application.services.commande_progress import refresh_commande
from src.domain.events.all_events import BidDamageReportedEvent
from src.shared.constants import BidonStatus, PLACEABLE_STATUSES
from src.shared.exceptions import BidonNotFoundError, InvalidStatusError, ValidationError


class HandleDamageUseCase:
    """Handle damaged bidon report"""
    
    ALLOWED = (*PLACEABLE_STATUSES, BidonStatus.IN_STOCK, BidonStatus.EXITED)
    
    def __init__(self, bidon_repo, zone_repo, commande_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.commande_repo = commande_repo
        self.event_bus = event_bus
    
    def execute(self, bidon_id: str, reason: str, operator_id: str = "SYSTEM") -> dict:
        """
        Args:
            bidon_id: Damaged bidon (accepted, in stock, or already exited)
            reason: What happened (20 characters minimum)
        """
        reason = (reason or "").strip()
        if len(reason) < 20:
            raise ValidationError("La raison doit contenir au moins 20 caractères")
        
        bidon = self.bidon_repo.get_by_id(bidon_id)
        if not bidon:
            raise BidonNotFoundError(f"Bidon {bidon_id} introuvable")
        if bidon.statut == BidonStatus.DAMAGED:
            raise InvalidStatusError(f"Le bidon {bidon_id} est déjà déclaré endommagé")
        if bidon.statut not in self.ALLOWED:
            raise InvalidStatusError(
                f"Le bidon {bidon_id} n'est ni en stock ni sorti : dommage impossible à déclarer"
            )
        
        previous, zone_id = bidon.statut, bidon.zone_id
        bidon.mark_damaged()
        bidon.damage_reason = reason
        bidon.damage_operator_id = operator_id
        self.bidon_repo.save(bidon)
        self.zone_repo.recount(zone_id)
        refresh_commande(self.commande_repo, self.bidon_repo, bidon.cmd_id)
        
        self.event_bus.publish(BidDamageReportedEvent(
            bidon_id=bidon_id, commande_id=bidon.cmd_id, reason=reason, operator_id=operator_id
        ))
        place = f", place libérée en {zone_id}" if zone_id else ""
        return {
            "success": True,
            "bidon_id": bidon_id,
            "previous_status": previous.value,
            "new_status": bidon.statut.value,
            "zone_id": zone_id,
            "occupancy_decremented": zone_id is not None,
            "operator_id": operator_id,
            "message": f"Dommage enregistré pour {bidon_id}{place}"
        }