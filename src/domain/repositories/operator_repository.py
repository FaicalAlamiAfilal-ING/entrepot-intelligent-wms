"""
Abstract Operator Repository Interface

Defines the contract for Operator (User) persistence operations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional

from src.domain.entities.operator import Operator, OperatorRole


class OperatorRepository(ABC):
    """Abstract repository for Operator persistence"""
    
    @abstractmethod
    def save(self, operator: Operator) -> Operator:
        """
        Persist an operator to database
        
        Args:
            operator: Operator entity to save
            
        Returns:
            Saved operator
        """
        pass
    
    @abstractmethod
    def get_by_id(self, operator_id: str) -> Optional[Operator]:
        """
        Retrieve operator by ID
        
        Args:
            operator_id: Unique operator identifier
            
        Returns:
            Operator entity or None if not found
        """
        pass
    
    @abstractmethod
    def get_by_username(self, username: str) -> Optional[Operator]:
        """
        Retrieve operator by username
        
        Args:
            username: Operator username
            
        Returns:
            Operator entity or None if not found
        """
        pass
    
    @abstractmethod
    def find_by_role(self, role: OperatorRole) -> List[Operator]:
        """
        Find all operators with a specific role
        
        Args:
            role: Operator role (PURCHASING, WAREHOUSE, ADMIN)
            
        Returns:
            List of operators with that role
        """
        pass
    
    @abstractmethod
    def find_all_active(self) -> List[Operator]:
        """
        Find all active operators
        
        Returns:
            List of active operators
        """
        pass
    
    @abstractmethod
    def update_role(self, operator_id: str, new_role: OperatorRole) -> bool:
        """
        Update operator role
        
        Args:
            operator_id: Operator ID
            new_role: New role to assign
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def deactivate(self, operator_id: str) -> bool:
        """
        Deactivate an operator (soft delete)
        
        Args:
            operator_id: Operator ID
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def count_by_role(self, role: OperatorRole) -> int:
        """
        Count operators with a specific role
        
        Args:
            role: Operator role
            
        Returns:
            Number of operators with that role
        """
        pass
