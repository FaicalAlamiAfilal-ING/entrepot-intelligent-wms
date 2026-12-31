"""
Use Case: Confirm Relocation

Monitoring Workflow - Phase 3

Flow:
1. Operator confirms relocation needed for zone in alert
2. Move its bidons to the new zone (their FIFO date does not change)
3. Update zone occupancy
4. Close alert
"""

from src.application.use_cases.monitoring.manage_alerts_use_case import get_active_alert
from src.domain.events.all_events import RelocationConfirmedEvent
from src.shared.constants import AlertStatus, BidonStatus
from src.shared.exceptions import InsufficientCapacityError, InvalidStatusError, ZoneNotFoundError


class ConfirmRelocationUseCase:
    """Operator confirms relocation of bidons from problematic zone"""
    
    def __init__(self, bidon_repo, zone_repo, alert_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.alert_repo = alert_repo
        self.event_bus = event_bus
    
    def execute(
        self, alert_id: str, source_zone_id: str, target_zone_id: str, operator_id: str = "SYSTEM"
    ) -> dict:
        """
        Args:
            alert_id: Alert that triggered relocation
            source_zone_id: Zone with problem (must be the zone of the alert)
            target_zone_id: Storage zone to move bidons to
        """
        alert = get_active_alert(self.alert_repo, alert_id)
        if alert.zone_id != source_zone_id:
            raise InvalidStatusError(f"Cette alerte concerne la zone {alert.zone_id}, pas {source_zone_id}")
        
        target = self.zone_repo.get_by_id(target_zone_id)
        if not target:
            raise ZoneNotFoundError(f"Zone {target_zone_id} introuvable")
        if target_zone_id == source_zone_id:
            raise InvalidStatusError("La zone d'arrivée doit être différente de la zone de départ")
        if not target.is_storage_zone:
            raise InvalidStatusError(f"La zone {target_zone_id} n'est pas une zone de stockage")
        
        bidons = self.bidon_repo.find_by_zone_and_status(source_zone_id, BidonStatus.IN_STOCK)
        if not bidons:
            raise InvalidStatusError(f"Aucun bidon à déplacer dans la zone {source_zone_id}")
        if not target.has_capacity_for(len(bidons)):
            raise InsufficientCapacityError(
                f"La zone {target_zone_id} n'a que {target.available_capacity} place(s) "
                f"pour {len(bidons)} bidon(s)"
            )
        
        move_bidons(self.bidon_repo, self.zone_repo, bidons, [(target_zone_id, len(bidons))])
        self.alert_repo.resolve(
            alert_id, operator_id, f"{len(bidons)} bidon(s) déplacé(s) vers {target_zone_id}"
        )
        self.event_bus.publish(RelocationConfirmedEvent(
            alert_id=alert_id, zone_id_from=source_zone_id, zone_id_to=target_zone_id,
            bidons_relocated=len(bidons), operator_id=operator_id
        ))
        
        return {
            "alert_id": alert_id,
            "source_zone_id": source_zone_id,
            "target_zone_id": target_zone_id,
            "bidons_relocated": len(bidons),
            "source_zone_occupancy_after": self.zone_repo.get_occupancy(source_zone_id),
            "target_zone_occupancy_after": self.zone_repo.get_occupancy(target_zone_id),
            "alert_status": AlertStatus.RESOLVED.value,
            "message": f"{len(bidons)} bidon(s) déplacé(s) de {source_zone_id} vers {target_zone_id}"
        }


def move_bidons(bidon_repo, zone_repo, bidons: list, plan: list) -> None:
    """Move stored bidons following [(zone, count)...] and update the counters"""
    sources = {b.zone_id for b in bidons}
    queue = list(bidons)
    for zone_id, count in plan:
        batch, queue = queue[:count], queue[count:]
        for bidon in batch:
            bidon.relocate_zone(zone_id)
            bidon_repo.stage(bidon)
    zone_repo.recount(*sources, *(zone_id for zone_id, _ in plan))  # flush + commit