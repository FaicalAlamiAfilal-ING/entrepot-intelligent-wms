"""
Commande Entity - Represents a BC (Bon de Commande) workflow

Business Logic:
- Commande owns multiple Bidons
- Tracks which BL(s) are linked to it
- Calculates conformity percentage (e.g., 48/50 = 96%)
- Manages statut transitions through the workflow
"""

from datetime import datetime
from typing import List, Optional

from src.shared.constants import CommandeStatus, BidonStatus
from src.shared.exceptions import (
    CommandeNotFoundError,
    CommandeInvalidStateError,
)


class Commande:
    """
    Domain Entity: Commande (Purchase Order)
    
    This is an AGGREGATE ROOT - it owns multiple Bidons and coordinates their workflow.
    
    Workflow:
    1. Created with BC data (by Achat)
    2. BL uploaded and linked (by Entrepôt)
    3. Bidons weighed and conformity checked
    4. Bidons placed in zones (if conforme)
    5. Sortie when all processed
    
    Invariants:
    - commande_id is unique and immutable
    - Each bidon can belong to only one commande
    - conformity_percent is calculated from bidon statuses
    - Cannot transition to SORTIE until all bidons processed
    """
    
    def __init__(
        self,
        commande_id: str,
        bc_reference: str,
        qty_expected: int,
        operator_id: str,
        quantity_expected_kg: float = None,
        date_souhaitee: Optional[datetime] = None,
    ):
        """Initialize a commande"""
        if not commande_id or len(commande_id.strip()) == 0:
            raise ValueError("commande_id cannot be empty")
        
        if qty_expected is not None and qty_expected <= 0:
            raise ValueError("qty_expected must be > 0")
        
        self._commande_id = commande_id
        self._bc_reference = bc_reference
        self._qty_expected = qty_expected
        self._operator_id_created = operator_id
        
        # Store dates and quantities
        self._quantity_expected_kg = quantity_expected_kg or (qty_expected * 30)  # Default: qty_expected bidons * 30kg
        self._date_souhaitee = date_souhaitee
        
        self._statut = CommandeStatus.PENDING_WEIGHING
        self._bidons: List[str] = []  # bidon_ids owned by this commande
        self._bl_reference: Optional[str] = None
        self._created_at = datetime.now()
        self._updated_at = datetime.now()

        # Tracking fields (restored from DB by repository)
        self._qty_received_kg: float = 0.0
        self._qty_received_bidons: int = 0
        self._qty_exited_kg: float = 0.0
        self._qty_exited_bidons: int = 0
        self._date_pesee_start: Optional[datetime] = None
        self._date_pesee_end: Optional[datetime] = None
        self._date_placement_start: Optional[datetime] = None
        self._date_placement_end: Optional[datetime] = None
        self._date_completion: Optional[datetime] = None
    
    # ========================================================================
    # PROPERTIES (Read-only)
    # ========================================================================
    
    @property
    def commande_id(self) -> str:
        """Unique commande identifier"""
        return self._commande_id
    
    @property
    def bc_reference(self) -> str:
        """Reference to BC (Bon de Commande)"""
        return self._bc_reference
    
    @property
    def bl_reference(self) -> Optional[str]:
        """Reference to BL (Bon de Livraison) if linked"""
        return self._bl_reference
    
    @property
    def qty_expected(self) -> int:
        """Number of bidons expected"""
        return self._qty_expected
    
    @property
    def qty_received(self) -> int:
        """Number of bidons received"""
        return len(self._bidons)
    
    @property
    def statut(self) -> CommandeStatus:
        """Current status of commande"""
        return self._statut
    
    @property
    def bidons(self) -> List[str]:
        """List of bidon_ids in this commande"""
        return self._bidons.copy()
    
    @property
    def operator_id_created(self) -> str:
        """Operator who created this commande"""
        return self._operator_id_created
    
    @property
    def quantity_expected_kg(self) -> float:
        """Total quantity in kg"""
        return self._quantity_expected_kg
    
    @property
    def quantity_expected_bidons(self) -> int:
        """Number of bidons expected (same as qty_expected)"""
        return self._qty_expected
    
    @property
    def date_souhaitee(self) -> Optional[datetime]:
        """Expected delivery date"""
        return self._date_souhaitee
    
    @property
    def date_commande(self) -> datetime:
        """Date when commande was created"""
        return self._created_at
    
    # ========================================================================
    # CALCULATED PROPERTIES (derived from bidon states)
    # ========================================================================
    
    def get_conformity_stats(self, bidon_statuses: dict) -> dict:
        """
        Calculate conformity statistics based on bidon states
        
        bidon_statuses: dict mapping bidon_id -> BidonStatus
        
        Returns: {
            "qty_conforme": int,
            "qty_non_conforme": int,
            "qty_en_stock": int,
            "qty_damaged": int,
            "conformity_percent": float,  # conforme / (conforme + non_conforme)
        }
        """
        conforme = 0
        non_conforme = 0
        en_stock = 0
        damaged = 0
        
        for bidon_id in self._bidons:
            status = bidon_statuses.get(bidon_id)
            if status == BidonStatus.CONFORMING or status == BidonStatus.CONFORMING_OVERRIDE:
                conforme += 1
            elif status == BidonStatus.NON_CONFORMING:
                non_conforme += 1
            elif status == BidonStatus.IN_STOCK:
                en_stock += 1
            elif status == BidonStatus.DAMAGED:
                damaged += 1
        
        # Conformity percent: conforme / total_evaluated
        total_evaluated = conforme + non_conforme
        conformity_percent = (conforme / total_evaluated * 100) if total_evaluated > 0 else 0.0
        
        return {
            "qty_conforme": conforme,
            "qty_non_conforme": non_conforme,
            "qty_en_stock": en_stock,
            "qty_damaged": damaged,
            "conformity_percent": conformity_percent,
        }
    
    # ========================================================================
    # BUSINESS LOGIC METHODS
    # ========================================================================
    
    def add_bidon(self, bidon_id: str) -> None:
        """Add a bidon to this commande"""
        if bidon_id in self._bidons:
            raise ValueError(f"Bidon {bidon_id} already in commande {self._commande_id}")
        
        self._bidons.append(bidon_id)
        self._updated_at = datetime.now()
    
    def add_multiple_bidons(self, bidon_ids: List[str]) -> None:
        """Add multiple bidons"""
        for bidon_id in bidon_ids:
            if bidon_id not in self._bidons:
                self._bidons.append(bidon_id)
        self._updated_at = datetime.now()
    
    def link_bl(self, bl_reference: str) -> None:
        """Link a BL to this commande"""
        if not bl_reference or len(bl_reference.strip()) == 0:
            raise ValueError("bl_reference cannot be empty")
        
        self._bl_reference = bl_reference
        self._updated_at = datetime.now()
    
    def start_weighing(self) -> None:
        """Transition to WEIGHING_IN_PROGRESS status"""
        if self._statut != CommandeStatus.PENDING_WEIGHING:
            raise CommandeInvalidStateError(
                f"Cannot start weighing from status {self._statut.value}"
            )
        self._statut = CommandeStatus.WEIGHING_IN_PROGRESS
        self._updated_at = datetime.now()
    
    def complete_weighing(self) -> None:
        """Transition to PENDING_PLACEMENT after all bidons weighed"""
        if self._statut not in [CommandeStatus.WEIGHING_IN_PROGRESS]:
            raise CommandeInvalidStateError(
                f"Cannot complete weighing from status {self._statut.value}"
            )
        self._statut = CommandeStatus.PENDING_PLACEMENT
        self._updated_at = datetime.now()
    
    def start_placement(self) -> None:
        """Transition to PLACEMENT_EN_COURS"""
        if self._statut != CommandeStatus.PENDING_PLACEMENT:
            raise CommandeInvalidStateError(
                f"Cannot start placement from status {self._statut.value}"
            )
        self._statut = CommandeStatus.PLACEMENT_IN_PROGRESS
        self._updated_at = datetime.now()
    
    def complete_placement(self) -> None:
        """Transition to IN_STOCK"""
        if self._statut != CommandeStatus.PLACEMENT_IN_PROGRESS:
            raise CommandeInvalidStateError(
                f"Cannot complete placement from status {self._statut.value}"
            )
        self._statut = CommandeStatus.IN_STOCK
        self._updated_at = datetime.now()
    
    def mark_complete(self) -> None:
        """Transition to COMPLETE"""
        if self._statut != CommandeStatus.IN_STOCK:
            raise CommandeInvalidStateError(
                f"Cannot complete from status {self._statut.value}"
            )
        self._statut = CommandeStatus.COMPLETE
        self._updated_at = datetime.now()
    
    def mark_sortie(self) -> None:
        """Transition to SORTIE (all bidons exited)"""
        if self._statut not in [CommandeStatus.COMPLETE, CommandeStatus.IN_STOCK]:
            raise CommandeInvalidStateError(
                f"Cannot mark sortie from status {self._statut.value}"
            )
        self._statut = CommandeStatus.EXITED
        self._updated_at = datetime.now()
    
    def cancel(self, reason: str) -> None:
        """Cancel the commande"""
        if not reason or len(reason.strip()) == 0:
            raise ValueError("reason cannot be empty")
        
        self._statut = CommandeStatus.CANCELLED
        self._updated_at = datetime.now()
    
    def is_complete(self) -> bool:
        """Check if all bidons received"""
        return len(self._bidons) == self._qty_expected
    
    def is_ready_for_sortie(self) -> bool:
        """Check if commande can be marked for sortie"""
        return self._statut in [
            CommandeStatus.COMPLETE,
            CommandeStatus.IN_STOCK,
        ]
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "commande_id": self._commande_id,
            "bc_reference": self._bc_reference,
            "bl_reference": self._bl_reference,
            "qty_expected": self._qty_expected,
            "qty_received": self.qty_received,
            "statut": self._statut.value,
            "bidons_count": len(self._bidons),
            "is_complete": self.is_complete(),
            "operator_created": self._operator_id_created,
            "created_at": self._created_at.isoformat(),
            "updated_at": self._updated_at.isoformat(),
        }
    
    def __repr__(self) -> str:
        return (
            f"Commande({self._commande_id}, {self._bc_reference}, "
            f"{len(self._bidons)}/{self._qty_expected} bidons, {self._statut.value})"
        )
