"""
Abstract Commande Repository Interface

Defines the contract for Commande (Purchase Order) persistence operations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime

from src.domain.entities.commande import Commande, CommandeStatus


class CommandeRepository(ABC):
    """Abstract repository for Commande persistence"""
    
    @abstractmethod
    def save(self, commande: Commande) -> Commande:
        """
        Persist a commande to database
        
        Args:
            commande: Commande entity to save
            
        Returns:
            Saved commande
        """
        pass
    
    @abstractmethod
    def get_by_id(self, cmd_id: str) -> Optional[Commande]:
        """
        Retrieve commande by ID
        
        Args:
            cmd_id: Unique commande identifier
            
        Returns:
            Commande entity or None if not found
        """
        pass
    
    @abstractmethod
    def find_by_status(self, status: CommandeStatus) -> List[Commande]:
        """
        Find all commandes with a specific status

        Args:
            status: Commande status to filter by

        Returns:
            List of commandes with that status
        """
        pass

    @abstractmethod
    def find_by_statuses(self, statuses: List[CommandeStatus]) -> List[Commande]:
        """
        Find all commandes whose status is in the given set.
        Implementations MUST push the filter to the database (SQL IN clause)
        rather than fetching all rows and filtering in Python.

        Args:
            statuses: Collection of CommandeStatus values to include

        Returns:
            List of commandes whose status matches any of the given values
        """
        pass
    
    @abstractmethod
    def find_pending(self) -> List[Commande]:
        """
        Find all commandes pending (EN_COURS status)
        
        Returns:
            List of pending commandes
        """
        pass
    
    @abstractmethod
    def find_by_date_range(self, start_date: datetime, end_date: datetime) -> List[Commande]:
        """
        Find commandes within a date range
        
        Args:
            start_date: Start of range
            end_date: End of range
            
        Returns:
            List of commandes in date range
        """
        pass
    
    @abstractmethod
    def update_status(self, cmd_id: str, new_status: CommandeStatus) -> bool:
        """
        Update commande status
        
        Args:
            cmd_id: Commande ID
            new_status: New status to set
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def increment_received_quantity(self, cmd_id: str, quantity_kg: float) -> bool:
        """
        Increment the received quantity for a commande
        
        Args:
            cmd_id: Commande ID
            quantity_kg: Amount to add
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def count_bidons(self, cmd_id: str) -> int:
        """
        Count total bidons for a commande
        
        Args:
            cmd_id: Commande ID
            
        Returns:
            Number of bidons for that commande
        """
        pass
    
    @abstractmethod
    def get_all(self) -> List[Commande]:
        """
        Get all commandes
        
        Returns:
            List of all commandes
        """
        pass
