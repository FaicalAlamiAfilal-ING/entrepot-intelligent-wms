"""
Abstract Proposal Repository Interface

Defines the contract for Proposal (Operator Decisions) persistence operations.
Proposals are the mechanism for 3-phase workflows (Propose → Confirm → Execute).
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime

from src.domain.entities.proposal import Proposal, ProposalStatus, ProposalType


class ProposalRepository(ABC):
    """Abstract repository for Proposal persistence"""
    
    @abstractmethod
    def save(self, proposal: Proposal) -> Proposal:
        """
        Persist a proposal to database
        
        Args:
            proposal: Proposal entity to save
            
        Returns:
            Saved proposal
        """
        pass
    
    @abstractmethod
    def get_by_id(self, proposal_id: str) -> Optional[Proposal]:
        """
        Retrieve proposal by ID
        
        Args:
            proposal_id: Unique proposal identifier
            
        Returns:
            Proposal entity or None if not found
        """
        pass
    
    @abstractmethod
    def find_by_commande(self, cmd_id: str) -> List[Proposal]:
        """
        Find all proposals for a commande
        
        Args:
            cmd_id: Commande ID
            
        Returns:
            List of proposals for that commande
        """
        pass
    
    @abstractmethod
    def find_by_bidon(self, bidon_id: str) -> List[Proposal]:
        """
        Find all proposals involving a specific bidon
        
        Args:
            bidon_id: Bidon ID
            
        Returns:
            List of proposals for that bidon
        """
        pass
    
    @abstractmethod
    def find_by_status(self, status: ProposalStatus) -> List[Proposal]:
        """
        Find proposals by status (PENDING, CONFIRMED, REJECTED)
        
        Args:
            status: Proposal status to filter by
            
        Returns:
            List of proposals with that status
        """
        pass
    
    @abstractmethod
    def find_by_type(self, proposal_type: ProposalType) -> List[Proposal]:
        """
        Find proposals by type (WEIGHING, PLACEMENT, SENSOR, SORTIE)
        
        Args:
            proposal_type: Type of proposal
            
        Returns:
            List of proposals of that type
        """
        pass
    
    @abstractmethod
    def find_pending_for_commande(self, cmd_id: str) -> List[Proposal]:
        """
        Find all PENDING proposals for a commande
        Operator needs to confirm these
        
        Args:
            cmd_id: Commande ID
            
        Returns:
            List of pending proposals
        """
        pass
    
    @abstractmethod
    def update_status(self, proposal_id: str, new_status: ProposalStatus) -> bool:
        """
        Update proposal status
        
        Args:
            proposal_id: Proposal ID
            new_status: New status (typically CONFIRMED or REJECTED)
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def confirm(self, proposal_id: str, operator_id: str, choice: str, comment: Optional[str] = None) -> bool:
        """
        Confirm a proposal with operator choice
        
        Args:
            proposal_id: Proposal ID
            operator_id: Operator confirming
            choice: Choice made (e.g., "A", "B", "C" for weighing)
            comment: Optional operator comment
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def reject(self, proposal_id: str, operator_id: str, reason: str) -> bool:
        """
        Reject a proposal
        
        Args:
            proposal_id: Proposal ID
            operator_id: Operator rejecting
            reason: Reason for rejection
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def count_pending(self) -> int:
        """
        Count total pending proposals (awaiting operator confirmation)
        
        Returns:
            Number of pending proposals
        """
        pass
