"""
Abstract Bidon Repository Interface

Defines the contract for Bidon persistence operations.
Implementations must handle database access without exposing ORM details.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime

from src.domain.entities.bidon import Bidon, BidonStatus
from src.shared.constants import ConformityStatus


class BidonRepository(ABC):
    """Abstract repository for Bidon persistence"""
    
    @abstractmethod
    def save(self, bidon: Bidon) -> Bidon:
        """
        Persist a bidon to database
        
        Args:
            bidon: Bidon entity to save
            
        Returns:
            Saved bidon (may have generated fields like DB id)
        """
        pass
    
    @abstractmethod
    def get_by_id(self, bidon_id: str) -> Optional[Bidon]:
        """
        Retrieve bidon by ID
        
        Args:
            bidon_id: Unique bidon identifier
            
        Returns:
            Bidon entity or None if not found
        """
        pass
    
    @abstractmethod
    def find_all(self) -> List[Bidon]:
        """
        Retrieve all bidons in the database
        
        Returns:
            List of all bidons
        """
        pass
    
    @abstractmethod
    def find_by_commande(self, cmd_id: str) -> List[Bidon]:
        """
        Find all bidons for a specific commande (order)
        
        Args:
            cmd_id: Commande ID
            
        Returns:
            List of bidons (empty if none found)
        """
        pass
    
    @abstractmethod
    def find_by_bl(self, bl_id: str) -> List[Bidon]:
        """
        Find all bidons for a specific BL (Bon de Livraison)
        
        Args:
            bl_id: BL identifier
            
        Returns:
            List of bidons from that BL
        """
        pass
    
    @abstractmethod
    def find_by_zone(self, zone_id: str) -> List[Bidon]:
        """
        Find all bidons in a specific zone
        
        Args:
            zone_id: Zone identifier (Z01-Z06)
            
        Returns:
            List of bidons in that zone
        """
        pass
    
    @abstractmethod
    def find_by_status(self, status: BidonStatus) -> List[Bidon]:
        """
        Find all bidons with a specific status
        
        Args:
            status: Bidon status to filter by
            
        Returns:
            List of bidons with that status
        """
        pass
    
    @abstractmethod
    def find_conforme_by_date(self, oldest_first: bool = True) -> List[Bidon]:
        """
        Find all CONFORMING bidons sorted by creation date
        Used for FIFO selection during sortie (exit)

        Args:
            oldest_first: If True, sort oldest first (FIFO). If False, newest first.

        Returns:
            List of CONFORMING bidons sorted by date
        """
        pass
    
    @abstractmethod
    def find_in_stock(self) -> List[Bidon]:
        """
        Find all bidons currently IN_STOCK (ready for exit)
        
        Returns:
            List of bidons in IN_STOCK status
        """
        pass
    
    @abstractmethod
    def find_waiting_weighing(self) -> List[Bidon]:
        """
        Find all bidons waiting to be weighed
        
        Returns:
            List of bidons in PENDING_WEIGHING status
        """
        pass
    
    @abstractmethod
    def find_waiting_placement(self) -> List[Bidon]:
        """
        Find all bidons waiting to be placed in a zone
        
        Returns:
            List of bidons in PENDING_PLACEMENT status
        """
        pass
    
    @abstractmethod
    def find_non_conformes(self) -> List[Bidon]:
        """
        Find all non-conformes NOT in Z07 yet
        
        Returns:
            List of bidons with NON_CONFORMING status (excluding those already moved to Z07)
        """
        pass
    
    @abstractmethod
    def update_status(self, bidon_id: str, new_status: BidonStatus) -> bool:
        """
        Update bidon status in database
        
        Args:
            bidon_id: Bidon ID
            new_status: New status to set
            
        Returns:
            True if successful, False if bidon not found
        """
        pass
    
    @abstractmethod
    def update_zone(self, bidon_id: str, zone_id: Optional[str]) -> bool:
        """
        Update bidon's zone assignment
        
        Args:
            bidon_id: Bidon ID
            zone_id: New zone (or None to unassign)
            
        Returns:
            True if successful, False if bidon not found
        """
        pass
    
    @abstractmethod
    def count_by_status(self, status: BidonStatus) -> int:
        """
        Count bidons with a specific status
        
        Args:
            status: Status to count
            
        Returns:
            Number of bidons with that status
        """
        pass
    
    @abstractmethod
    def count_in_zone(self, zone_id: str) -> int:
        """
        Count bidons currently in a zone
        
        Args:
            zone_id: Zone identifier
            
        Returns:
            Number of bidons in that zone
        """
        pass
