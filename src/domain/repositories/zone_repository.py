"""
Abstract Zone Repository Interface

Defines the contract for Zone (Warehouse Storage) persistence operations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional

from src.domain.entities.zone import Zone


class ZoneRepository(ABC):
    """Abstract repository for Zone persistence"""
    
    @abstractmethod
    def save(self, zone: Zone) -> Zone:
        """
        Persist a zone to database
        
        Args:
            zone: Zone entity to save
            
        Returns:
            Saved zone
        """
        pass
    
    @abstractmethod
    def get_by_id(self, zone_id: str) -> Optional[Zone]:
        """
        Retrieve zone by ID
        
        Args:
            zone_id: Zone identifier (Z01-Z06)
            
        Returns:
            Zone entity or None if not found
        """
        pass
    
    @abstractmethod
    def get_all_zones(self) -> List[Zone]:
        """
        Retrieve all warehouse zones
        
        Returns:
            List of all zones (should always be 6: Z01-Z06)
        """
        pass
    
    @abstractmethod
    def get_zones_by_proximity(self, proximity: str) -> List[Zone]:
        """
        Get zones filtered by proximity (RIGHT, MIDDLE, LEFT)
        
        Args:
            proximity: Proximity level (closer to atelier first)
            
        Returns:
            List of zones with that proximity
        """
        pass
    
    @abstractmethod
    def find_available_zones(self, min_capacity: int = 1) -> List[Zone]:
        """
        Find zones with available capacity
        
        Args:
            min_capacity: Minimum available places needed
            
        Returns:
            List of zones with at least min_capacity available
        """
        pass
    
    @abstractmethod
    def update_occupancy(self, zone_id: str, occupied_count: int) -> bool:
        """
        Update number of occupied places in a zone
        
        Args:
            zone_id: Zone ID
            occupied_count: New occupancy count
            
        Returns:
            True if successful, False if zone not found
        """
        pass
    
    @abstractmethod
    def increment_occupancy(self, zone_id: str, count: int = 1) -> bool:
        """
        Increment occupancy count (add bidons)
        
        Args:
            zone_id: Zone ID
            count: Number of bidons to add (default 1)
            
        Returns:
            True if successful, False if zone not found or insufficient capacity
        """
        pass
    
    @abstractmethod
    def decrement_occupancy(self, zone_id: str, count: int = 1) -> bool:
        """
        Decrement occupancy count (remove bidons)
        
        Args:
            zone_id: Zone ID
            count: Number of bidons to remove (default 1)
            
        Returns:
            True if successful, False if zone not found
        """
        pass
    
    @abstractmethod
    def get_available_capacity(self, zone_id: str) -> int:
        """
        Get available capacity in a zone
        
        Args:
            zone_id: Zone ID
            
        Returns:
            Number of available places (0 if full or not found)
        """
        pass
    
    @abstractmethod
    def get_occupancy(self, zone_id: str) -> int:
        """
        Get current occupancy of a zone
        
        Args:
            zone_id: Zone ID
            
        Returns:
            Number of bidons currently in zone
        """
        pass
