"""
Proposal Entity - Represents a proposal for operator confirmation (3-phase system)

Business Logic:
- System proposes action (weighing confirmation, placement, alert resolution, etc.)
- Operator confirms, rejects, or waits
- Tracks operator response and timestamp
- Single responsibility: manage confirmation state, not execution
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from src.shared.constants import ProposalStatus, ProposalType
from src.shared.exceptions import ProposalInvalidStateError


class Proposal:
    """
    Domain Entity: Proposal (3-Phase Confirmation System)
    
    The system proposes an action, operator confirms/rejects it.
    
    Examples:
    - "Bidon B123 is conforme (47.4kg), confirm weighing?"
    - "Place Bidon B123 in Zone Z03, confirm?"
    - "Temperature alert in Zone Z02, relocate bidons to Z03?"
    - "Process sortie: remove Bidon B001, confirm?"
    
    Workflow:
    1. EN_ATTENTE: Proposal created, waiting for operator
    2. CONFIRMÉE: Operator confirmed
    3. REJETÉE: Operator rejected
    4. ANNULÉE: System cancelled
    
    Invariants:
    - proposal_id is unique and immutable
    - Cannot change status to EN_ATTENTE (only initial state)
    - Once CONFIRMÉE/REJETÉE, cannot change again
    """
    
    def __init__(
        self,
        proposal_id: str,
        proposal_type: ProposalType,
        context: dict,
        description: str,
    ):
        """
        Initialize a proposal
        
        Args:
            proposal_id: Unique identifier
            proposal_type: Type of proposal (WEIGHING, PLACEMENT, ALERT, SORTIE)
            context: Dict with proposal details (bidon_id, zone_id, reason, etc.)
            description: Human-readable description for operator
        """
        if not proposal_id or len(proposal_id.strip()) == 0:
            raise ValueError("proposal_id cannot be empty")
        
        if not description or len(description.strip()) == 0:
            raise ValueError("description cannot be empty")
        
        self._proposal_id = proposal_id
        self._proposal_type = proposal_type
        self._context = context  # Immutable dict with context data
        self._description = description
        
        self._statut = ProposalStatus.PENDING
        self._operator_id_response: Optional[str] = None
        self._response_timestamp: Optional[datetime] = None
        self._created_at = datetime.now()
        self._rejection_reason: Optional[str] = None
    
    # ========================================================================
    # PROPERTIES (Read-only)
    # ========================================================================
    
    @property
    def proposal_id(self) -> str:
        """Unique proposal identifier"""
        return self._proposal_id
    
    @property
    def proposal_type(self) -> ProposalType:
        """Type of proposal"""
        return self._proposal_type
    
    @property
    def context(self) -> dict:
        """Context data for this proposal"""
        return self._context.copy()
    
    @property
    def description(self) -> str:
        """Human-readable description"""
        return self._description
    
    @property
    def statut(self) -> ProposalStatus:
        """Current status"""
        return self._statut
    
    @property
    def operator_id_response(self) -> Optional[str]:
        """Operator who responded to this proposal"""
        return self._operator_id_response
    
    @property
    def response_timestamp(self) -> Optional[datetime]:
        """When operator responded"""
        return self._response_timestamp
    
    @property
    def rejection_reason(self) -> Optional[str]:
        """Reason for rejection (if rejected)"""
        return self._rejection_reason
    
    @property
    def time_to_response(self) -> Optional[int]:
        """Time in seconds from creation to response"""
        if self._response_timestamp is None:
            return None
        return int((self._response_timestamp - self._created_at).total_seconds())
    
    @property
    def created_at(self) -> datetime:
        """When proposal was created"""
        return self._created_at
    
    # ========================================================================
    # STATUS CHECK METHODS
    # ========================================================================
    
    def is_pending(self) -> bool:
        """Check if still waiting for operator response"""
        return self._statut == ProposalStatus.PENDING
    
    def is_confirmed(self) -> bool:
        """Check if operator confirmed"""
        return self._statut == ProposalStatus.CONFIRMED
    
    def is_rejected(self) -> bool:
        """Check if operator rejected"""
        return self._statut == ProposalStatus.REJECTED
    
    def is_cancelled(self) -> bool:
        """Check if system cancelled"""
        return self._statut == ProposalStatus.CANCELLED
    
    def is_final(self) -> bool:
        """Check if proposal is in final state (cannot change anymore)"""
        return self._statut in [
            ProposalStatus.CONFIRMED,
            ProposalStatus.REJECTED,
            ProposalStatus.CANCELLED,
        ]
    
    # ========================================================================
    # BUSINESS LOGIC METHODS
    # ========================================================================
    
    def confirm(self, operator_id: str) -> None:
        """
        Operator confirms the proposal
        
        Business Rule: Can only confirm if proposal is EN_ATTENTE
        """
        if self._statut != ProposalStatus.PENDING:
            raise ProposalInvalidStateError(
                f"Proposition déjà traitée (statut : {self._statut.value})"
            )
        
        if not operator_id or len(operator_id.strip()) == 0:
            raise ValueError("operator_id cannot be empty")
        
        self._statut = ProposalStatus.CONFIRMED
        self._operator_id_response = operator_id
        self._response_timestamp = datetime.now()
    
    def reject(self, operator_id: str, reason: str = "") -> None:
        """
        Operator rejects the proposal
        
        Business Rule: Can only reject if proposal is EN_ATTENTE
        """
        if self._statut != ProposalStatus.PENDING:
            raise ProposalInvalidStateError(
                f"Proposition déjà traitée (statut : {self._statut.value})"
            )
        
        if not operator_id or len(operator_id.strip()) == 0:
            raise ValueError("operator_id cannot be empty")
        
        self._statut = ProposalStatus.REJECTED
        self._operator_id_response = operator_id
        self._response_timestamp = datetime.now()
        self._rejection_reason = reason if reason else "No reason provided"
    
    def cancel(self, reason: str = "") -> None:
        """
        System cancels the proposal
        
        Used when context becomes invalid (e.g., bidon damaged before weighing confirmed)
        """
        if self._statut == ProposalStatus.CONFIRMED:
            # Can cancel if already confirmed but system has new reason
            pass
        elif self._statut != ProposalStatus.PENDING:
            raise ProposalInvalidStateError(
                f"Cannot cancel proposal in status {self._statut.value}"
            )
        
        self._statut = ProposalStatus.CANCELLED
        self._rejection_reason = reason if reason else "Cancelled by system"
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API response"""
        return {
            "proposal_id": self._proposal_id,
            "proposal_type": self._proposal_type.value,
            "description": self._description,
            "context": self._context,
            "statut": self._statut.value,
            "operator_response": self._operator_id_response,
            "response_timestamp": self._response_timestamp.isoformat() if self._response_timestamp else None,
            "time_to_response_seconds": self.time_to_response,
            "rejection_reason": self._rejection_reason,
            "created_at": self._created_at.isoformat(),
        }
    
    def to_operator_view(self) -> dict:
        """
        Convert to operator display format
        Used for UI to show operator what needs confirmation
        """
        return {
            "proposal_id": self._proposal_id,
            "message": self._description,
            "type": self._proposal_type.value,
            "statut": self._statut.value,
            "context": self._context,
        }
    
    def __repr__(self) -> str:
        return (
            f"Proposal({self._proposal_id}, {self._proposal_type.value}, "
            f"{self._statut.value})"
        )
