"""
Zone Entity - Represents a warehouse storage zone (Z01-Z06)

Business Logic:
- Each zone has capacity of 100 places
- Zone tracks occupancy
- Zone knows its priority for allocation (Droite > Milieu > Gauche)
"""

from datetime import datetime
from typing import List, Optional

from src.shared.constants import ZONE_LAYOUT, ZONE_CAPACITY, SPECIAL_ZONES
from src.shared.exceptions import ZoneCapacityExceededError


class Zone:
    """
    Domain Entity: Zone (Warehouse Storage Area)
    
    Invariants:
    - zone_id is one of Z01-Z06 (stockage), Z00 (temporaire) or Z07 (zone rouge)
    - places_occupees never exceeds capacite_max (100)
    - bidons list is always consistent with places_occupees
    """
    
    def __init__(self, zone_id: str, occupancy: int = 0, total_weight_kg: float = 0.0, capacity: int = None):
        """Initialize a zone"""
        layout = ZONE_LAYOUT.get(zone_id) or SPECIAL_ZONES.get(zone_id)
        if layout is None:
            raise ValueError(f"Invalid zone_id: {zone_id}")
        
        self._zone_id = zone_id
        self._layout = layout
        self._is_red_zone = layout["proximity"] == "RED_ZONE"
        self._capacity = capacity or layout.get("capacity", ZONE_CAPACITY)
        self._occupancy = occupancy
        self._total_weight_kg = total_weight_kg
        self._bidons: List[str] = []  # bidon_id list
        self._created_at = datetime.now()
        self._updated_at = datetime.now()
    
    # ========================================================================
    # PROPERTIES (Read-only)
    # ========================================================================
    
    @property
    def zone_id(self) -> str:
        """Unique zone identifier"""
        return self._zone_id
    
    @property
    def row(self) -> int:
        """Zone row (1 or 2)"""
        return self._layout["row"]
    
    @property
    def col(self) -> int:
        """Zone column (1, 2, or 3)"""
        return self._layout["col"]
    
    @property
    def proximity(self) -> str:
        """Proximity to atelier (LEFT, MIDDLE, RIGHT)"""
        return self._layout["proximity"]
    
    @property
    def capacite_max(self) -> int:
        """Maximum capacity (100 places)"""
        return self._capacity
    
    @property
    def occupancy(self) -> int:
        """Number of places occupied"""
        return self._occupancy
    
    @property
    def current_occupancy(self) -> int:
        """Alias for occupancy (used by some use cases)"""
        return self._occupancy

    @property
    def places_occupees(self) -> int:
        """Number of places occupied (alias for compatibility)"""
        return self._occupancy

    @property
    def total_capacity(self) -> int:
        """Alias for capacite_max (used by some use cases)"""
        return self._capacity

    @property
    def available_capacity(self) -> int:
        """Number of places available"""
        return self._capacity - self._occupancy
    
    @property
    def places_libres(self) -> int:
        """Number of places available (alias for compatibility)"""
        return self._capacity - self._occupancy
    
    @property
    def total_weight_kg(self) -> float:
        """Total weight of bidons in this zone"""
        return self._total_weight_kg
    
    @property
    def is_storage_zone(self) -> bool:
        """True for Z01-Z06 (False for Z00 and Z07)"""
        return self._zone_id in ZONE_LAYOUT
    
    @property
    def bidons(self) -> List[str]:
        """List of bidon_ids in this zone"""
        return self._bidons.copy()
    
    @property
    def is_full(self) -> bool:
        """Check if zone is at capacity"""
        return self._occupancy >= self._capacity
    
    @property
    def is_empty(self) -> bool:
        """Check if zone is empty"""
        return self._occupancy == 0
    
    @property
    def occupancy_percent(self) -> float:
        """Occupancy as percentage"""
        return (self._occupancy / self._capacity) * 100
    
    # ========================================================================
    # BUSINESS LOGIC METHODS
    # ========================================================================
    
    def add_bidon(self, bidon_id: str) -> None:
        """
        Add a bidon to the zone
        
        Business Rule: Cannot exceed 100 places per zone
        """
        if self.is_full:
            raise ZoneCapacityExceededError(
                f"Zone {self._zone_id} is full ({self._occupancy}/{self._capacity})"
            )
        
        if bidon_id in self._bidons:
            raise ValueError(f"Bidon {bidon_id} already in zone {self._zone_id}")
        
        self._bidons.append(bidon_id)
        self._occupancy += 1
        self._updated_at = datetime.now()
    
    def add_multiple_bidons(self, bidon_ids: List[str]) -> None:
        """Add multiple bidons (batch operation)"""
        # Filter out duplicates BEFORE checking capacity
        new_ids = [bid for bid in bidon_ids if bid not in self._bidons]

        if self._occupancy + len(new_ids) > self._capacity:
            raise ZoneCapacityExceededError(
                f"Cannot add {len(new_ids)} bidons to {self._zone_id}. "
                f"Would exceed capacity: {self._occupancy} + {len(new_ids)} > {self._capacity}"
            )

        for bidon_id in new_ids:
            self._bidons.append(bidon_id)
            self._occupancy += 1

        self._updated_at = datetime.now()
    
    def remove_bidon(self, bidon_id: str) -> None:
        """Remove a bidon from the zone"""
        if bidon_id not in self._bidons:
            raise ValueError(f"Bidon {bidon_id} not in zone {self._zone_id}")
        
        self._bidons.remove(bidon_id)
        self._occupancy -= 1
        self._updated_at = datetime.now()
    
    def has_capacity_for(self, count: int) -> bool:
        """Check if zone has capacity for N bidons"""
        return self._occupancy + count <= self._capacity
    
    def can_accept_bidon(self) -> bool:
        """Check if zone can accept one more bidon"""
        return self.places_libres > 0
    
    def clear_all(self) -> None:
        """Clear all bidons from zone (admin operation)"""
        self._bidons.clear()
        self._occupancy = 0
        self._updated_at = datetime.now()
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API response"""
        return {
            "zone_id": self._zone_id,
            "row": self.row,
            "col": self.col,
            "proximity": self.proximity,
            "capacite_max": self._capacity,
            "places_occupees": self._occupancy,
            "places_libres": self.places_libres,
            "occupancy_percent": self.occupancy_percent,
            "is_full": self.is_full,
            "is_empty": self.is_empty,
            "bidons_count": len(self._bidons),
        }
    
    def __repr__(self) -> str:
        return (
            f"Zone({self._zone_id}, {self._occupancy}/{self._capacity} "
            f"places, {self.occupancy_percent:.0f}%)"
        )
