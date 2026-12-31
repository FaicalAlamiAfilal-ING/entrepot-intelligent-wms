"""
Use Case: Update Zone Occupancy

Placement Workflow - Phase 3

Flow:
1. Recalculate occupancy for zone from the bidons really present
2. Sync database with actual count
3. Publish event if the count changed
"""

from src.domain.events.all_events import ZoneOccupancyUpdatedEvent
from src.shared.exceptions import ZoneNotFoundError


class UpdateZoneOccupancyUseCase:
    """Recalculate and sync zone occupancy"""
    
    def __init__(self, bidon_repo, zone_repo, event_bus):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.event_bus = event_bus
    
    def execute(self, zone_id: str) -> dict:
        """
        Returns:
            dict with zone occupancy before/after, threshold status
        """
        zone = self.zone_repo.get_by_id(zone_id)
        if not zone:
            raise ZoneNotFoundError(f"Zone {zone_id} introuvable")
        
        before = zone.occupancy
        self.zone_repo.recount(zone_id)
        zone = self.zone_repo.get_by_id(zone_id)
        
        if before != zone.occupancy:
            self.event_bus.publish(ZoneOccupancyUpdatedEvent(
                zone_id=zone_id, current_occupancy=zone.occupancy
            ))
        
        return {
            "zone_id": zone_id,
            "occupancy_before": before,
            "occupancy_after": zone.occupancy,
            "total_capacity": zone.total_capacity,
            "occupancy_percent": round(zone.occupancy_percent, 2),
            "available_capacity": zone.available_capacity,
            "threshold_breached": zone.occupancy_percent >= 80,
            "bidons_synced": zone.occupancy
        }