"""
Business Rule: Zone Allocation Priority

Assign bidons to best zone based on:
1. Available capacity
2. Proximity (RIGHT > MIDDLE > LEFT)

Proximity order:
- RIGHT zones: Z03, Z06 (closest to exit, preferred)
- MIDDLE zones: Z02, Z05
- LEFT zones: Z01, Z04 (farthest from exit)

Z00 (temporaire) et Z07 (zone rouge) ne sont jamais proposées.
"""

from typing import List, Optional, Tuple

from src.domain.entities.zone import Zone
from src.shared.exceptions import NoAvailableZoneError


class ZoneAllocator:
    """Find best zone for bidons"""
    
    # Priority order: RIGHT > MIDDLE > LEFT
    ZONE_PRIORITIES = {
        "Z03": 0, "Z06": 0,  # RIGHT (closest to exit)
        "Z02": 1, "Z05": 1,  # MIDDLE
        "Z01": 2, "Z04": 2,  # LEFT (farthest from exit)
    }
    
    @staticmethod
    def get_zone_priority(zone_id: str) -> int:
        """0 = best (close to the exit), 99 = never proposed"""
        return ZoneAllocator.ZONE_PRIORITIES.get(zone_id, 99)
    
    @staticmethod
    def sort_zones(zones: List[Zone]) -> List[Zone]:
        """Storage zones only, best first (then the emptiest one)"""
        return sorted(
            (z for z in zones if z.is_storage_zone),
            key=lambda z: (ZoneAllocator.get_zone_priority(z.zone_id), -z.places_libres)
        )
    
    @staticmethod
    def find_best_zone(num_bidons: int, zones: List[Zone]) -> Optional[Zone]:
        """
        Find zone with:
        1. Enough capacity (100 max)
        2. Best proximity (RIGHT > MIDDLE > LEFT)
        
        Returns:
            Best zone, or None if no single zone can take all the bidons
        """
        for zone in ZoneAllocator.sort_zones(zones):
            if zone.has_capacity_for(num_bidons):
                return zone
        return None
    
    @staticmethod
    def plan_allocation(
        num_bidons: int, zones: List[Zone], first_zone_id: Optional[str] = None
    ) -> List[Tuple[str, int]]:
        """
        Plan de rangement : une seule zone si possible, sinon répartition
        sur plusieurs zones dans l'ordre de priorité.
        
        Args:
            num_bidons: nombre de bidons à ranger
            zones: zones de l'entrepôt
            first_zone_id: zone choisie par l'opérateur, remplie en premier
        
        Returns:
            [(zone_id, nombre de bidons), ...]
        
        Raises:
            NoAvailableZoneError: s'il n'y a pas assez de places au total
        """
        ordered = ZoneAllocator.sort_zones(zones)
        total_free = sum(max(0, z.places_libres) for z in ordered)
        if total_free < num_bidons:
            raise NoAvailableZoneError(
                f"Aucune zone disponible : {num_bidons} bidon(s) à ranger mais "
                f"seulement {total_free} place(s) libre(s) dans l'entrepôt"
            )
        
        if first_zone_id:
            ordered.sort(key=lambda z: z.zone_id != first_zone_id)  # tri stable
        else:
            best = ZoneAllocator.find_best_zone(num_bidons, ordered)
            if best:
                return [(best.zone_id, num_bidons)]
        
        plan, remaining = [], num_bidons
        for zone in ordered:
            if remaining == 0:
                break
            take = min(remaining, max(0, zone.places_libres))
            if take:
                plan.append((zone.zone_id, take))
                remaining -= take
        return plan