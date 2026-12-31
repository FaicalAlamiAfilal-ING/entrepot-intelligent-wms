"""
Business Rule: FIFO Selection for Exit

When atelier wants oil, select oldest bidons first.
If same date, prefer RIGHT zones (closer to exit).
"""

import math
from typing import List

from src.domain.entities.bidon import Bidon
from src.domain.services.zone_allocator import ZoneAllocator


class FIFOSelector:
    """Select bidons in FIFO order"""
    
    @staticmethod
    def sort_bidons(bidons: List[Bidon]) -> List[Bidon]:
        """
        Sort by:
        1. Entry date in stock (oldest first)
        2. Zone proximity, only to separate bidons that entered together
        3. Bidon ID (stable order)
        """
        return sorted(
            bidons,
            key=lambda b: (b.fifo_date, ZoneAllocator.get_zone_priority(b.zone_id), b.bidon_id)
        )
    
    @staticmethod
    def bidons_needed(quantity_kg: float, bidon_weight_kg: float = 30.0) -> int:
        """Number of whole bidons for a quantity (always rounded up)"""
        return math.ceil(quantity_kg / bidon_weight_kg)
    
    @staticmethod
    def select_bidons(
        quantity_kg: float,
        available_bidons: List[Bidon],
        bidon_weight_kg: float = 30.0
    ) -> dict:
        """
        Select oldest bidons until quantity reached.
        
        Args:
            quantity_kg: How much oil needed
            available_bidons: All bidons in stock
            bidon_weight_kg: Nominal weight per bidon (30kg)
        
        Returns:
            dict with:
            - selected_bidons: List of Bidon objects (in exit order)
            - total_kg: Nominal quantity selected
            - count: Number of bidons
            - quantity_needed: Original request
            - surplus_kg: Extra selected beyond request
        """
        needed = FIFOSelector.bidons_needed(quantity_kg, bidon_weight_kg)
        selected = FIFOSelector.sort_bidons(available_bidons)[:needed]
        total_kg = len(selected) * bidon_weight_kg
        
        return {
            "selected_bidons": selected,
            "total_kg": total_kg,
            "count": len(selected),
            "quantity_needed": quantity_kg,
            "surplus_kg": total_kg - quantity_kg
        }