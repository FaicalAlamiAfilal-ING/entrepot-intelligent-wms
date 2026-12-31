"""
Bidon Entity - Represents a single olive oil container (30kg)

Business Logic:
- A Bidon has a declared weight (30kg from BL)
- After weighing, it has a real weight from sensor
- Bidon KNOWS if it's conforme (within ±2.5% tolerance)
- Bidon tracks its lifecycle status and location
"""

from datetime import datetime
from typing import Optional

from src.domain.value_objects import Weight, Tolerance
from src.shared.constants import BidonStatus, ConformityStatus
from src.shared.exceptions import BidonAlreadyWeighedError, BidonInvalidWeightError, ValidationError, DomainException


class Bidon:
    """
    Domain Entity: Bidon (Olive Oil Container)
    
    Invariants:
    - bidon_id is unique and immutable
    - poids_declare is always 30kg (or configured default)
    - poids_reel is set only once during weighing
    - statut transitions follow domain rules
    """
    
    def __init__(
        self,
        bidon_id: str,
        bl_id: str,
        cmd_id: Optional[str] = None,
        poids_declare_kg: float = 30.0,
        sequence: Optional[int] = None,
    ):
        """Initialize a new Bidon"""
        self._bidon_id = bidon_id
        self._bl_id = bl_id
        self._cmd_id = cmd_id
        self._bc_reference: Optional[str] = None  # Optional BC reference when available
        self._poids_declare_kg = Weight(poids_declare_kg)
        self._poids_reel_kg: Optional[Weight] = None
        self._statut = BidonStatus.PENDING_WEIGHING
        self._conformity_status: Optional[ConformityStatus] = None
        self._zone_id: Optional[str] = None
        self._date_pesee: Optional[datetime] = None
        self._pesee_timestamp_initial: Optional[datetime] = None  # FROZEN initial weighing time
        self._status_at_weighing: Optional[str] = None  # Status when first weighed (frozen)
        self._conformity_origin: Optional[str] = None  # 'auto' or 'manual' (frozen)
        self._qr_code_path: Optional[str] = None
        self._sequence = sequence or 1
        
        # Operator confirmation fields
        self._conformity_source: Optional[str] = None  # 'auto', 'validation_manuelle', 'rejet_manuel'
        self._conformity_reason: Optional[str] = None  # Operator override reason
        self._confirmation_operator_id: Optional[str] = None
        self._confirmation_timestamp: Optional[datetime] = None
        self._pesee_timestamp: Optional[datetime] = None  # Log initial weighing timestamp
        
        # Placement fields
        self._placement_operator_id: Optional[str] = None  # Operator who placed in zone
        self._placement_timestamp: Optional[datetime] = None  # When placed in zone
        
        # Entrée en stock (sert au FIFO, ne change pas quand le bidon est déplacé)
        self.date_placement: Optional[datetime] = None
        
        # Tableau de sortie, sortie et dommage
        self.kanban_status: Optional[str] = None
        self.kanban_updated_at: Optional[datetime] = None
        self.last_zone_id: Optional[str] = None
        self.date_sortie: Optional[datetime] = None
        self.sortie_operator_id: Optional[str] = None
        self.damage_reason: Optional[str] = None
        self.date_dommage: Optional[datetime] = None
        self.damage_operator_id: Optional[str] = None
        
        self._created_at = datetime.now()
        self._updated_at = datetime.now()
    
    # ========================================================================
    # PROPERTIES (Read-only)
    # ========================================================================
    
    @property
    def bidon_id(self) -> str:
        """Unique identifier"""
        return self._bidon_id
    
    @property
    def sequence(self) -> int:
        """Sequence number within the delivery batch (used for QR / reference generation)"""
        return self._sequence

    @property
    def bl_id(self) -> str:
        """Linked BL (Bordereau Livraison)"""
        return self._bl_id
    
    @property
    def cmd_id(self) -> Optional[str]:
        """Linked Commande (Order)"""
        return self._cmd_id

    @property
    def bc_id(self) -> Optional[str]:
        """Preferred BC reference if available, otherwise the commande ID"""
        return self._bc_reference or self._cmd_id

    @property
    def bc_reference(self) -> Optional[str]:
        """Explicit BC reference accessor"""
        return self._bc_reference
    
    @property
    def poids_declare_kg(self) -> float:
        """Declared weight (from BL) in kg"""
        return self._poids_declare_kg.value
    
    @property
    def poids_reel_kg(self) -> Optional[float]:
        """Real weight (from sensor) in kg - None until weighed"""
        return self._poids_reel_kg.value if self._poids_reel_kg else None
    
    @property
    def statut(self) -> BidonStatus:
        """Current status in lifecycle"""
        return self._statut
    
    @property
    def conformity_status(self) -> Optional[ConformityStatus]:
        """Conformity result after weighing"""
        return self._conformity_status
    
    @property
    def zone_id(self) -> Optional[str]:
        """Current zone assignment (Z01-Z06)"""
        return self._zone_id
    
    @property
    def date_pesee(self) -> Optional[datetime]:
        """Timestamp of weighing"""
        return self._date_pesee
    
    @property
    def pesee_timestamp(self) -> Optional[datetime]:
        """Alias for date_pesee - initial weighing timestamp"""
        return self._pesee_timestamp or self._date_pesee
    
    @property
    def pesee_timestamp_initial(self) -> Optional[datetime]:
        """FROZEN initial weighing timestamp - never changes after first weighing"""
        return self._pesee_timestamp_initial
    
    @property
    def status_at_weighing(self) -> Optional[str]:
        """Status when first weighed - frozen for audit trail"""
        return self._status_at_weighing
    
    @property
    def conformity_origin(self) -> Optional[str]:
        """How status was determined (auto/manual) - frozen for audit trail"""
        return self._conformity_origin
    
    @property
    def qr_code_path(self) -> Optional[str]:
        """Path to generated QR code file"""
        return self._qr_code_path
    
    @property
    def conformity_source(self) -> Optional[str]:
        """Source of conformity decision: 'auto', 'validation_manuelle', 'rejet_manuel'"""
        return self._conformity_source
    
    @property
    def conformity_reason(self) -> Optional[str]:
        """Operator reason for override (if changed manually)"""
        return self._conformity_reason
    
    @property
    def confirmation_operator_id(self) -> Optional[str]:
        """ID of operator who confirmed the result"""
        return self._confirmation_operator_id
    
    @property
    def confirmation_timestamp(self) -> Optional[datetime]:
        """Timestamp when operator confirmed the result"""
        return self._confirmation_timestamp
    
    @property
    def placement_operator_id(self) -> Optional[str]:
        """ID of operator who placed bidon in zone"""
        return self._placement_operator_id
    
    @property
    def placement_timestamp(self) -> Optional[datetime]:
        """Timestamp when bidon was placed in zone"""
        return self._placement_timestamp
    
    @property
    def created_at(self) -> datetime:
        """When the bidon was received"""
        return self._created_at
    
    @property
    def fifo_date(self) -> datetime:
        """Date used for FIFO: entry in stock, otherwise reception"""
        return self.date_placement or self._placement_timestamp or self._created_at
    
    @property
    def is_weighed(self) -> bool:
        """Check if bidon has been weighed"""
        return self._poids_reel_kg is not None
    
    @property
    def is_conforme(self) -> bool:
        """Check if bidon is conforme (after weighing)"""
        if self._conformity_status is None:
            return False
        return self._conformity_status == ConformityStatus.CONFORMING
    
    @property
    def offset_kg(self) -> Optional[float]:
        """Absolute difference between declared and real weight"""
        if self._poids_reel_kg is None:
            return None
        return abs(self._poids_reel_kg.value - self._poids_declare_kg.value)
    
    @property
    def offset_percent(self) -> Optional[float]:
        """Percentage difference from declared weight"""
        if self._poids_reel_kg is None:
            return None
        offset = abs(self._poids_reel_kg.value - self._poids_declare_kg.value)
        return (offset / self._poids_declare_kg.value) * 100
    
    # ========================================================================
    # BUSINESS LOGIC METHODS
    # ========================================================================
    
    def weigh(
        self,
        poids_reel_kg: float,
        tolerance: Tolerance,
    ) -> ConformityStatus:
        """
        Record weight and check conformity
        
        Args:
            poids_reel_kg: Real weight measured by sensor
            tolerance: Tolerance specification (±2.5% = 0.75kg for 30kg)
        
        Returns:
            ConformityStatus: CONFORME or NON_CONFORME
        
        Raises:
            BidonAlreadyWeighedError: If already weighed
            BidonInvalidWeightError: If weight is invalid
        """
        # ✅ Business Rule: Cannot weigh twice
        if self.is_weighed:
            raise BidonAlreadyWeighedError(f"Le bidon {self._bidon_id} est déjà pesé")
        
        # ✅ Business Rule: Weight must be positive and reasonable
        if poids_reel_kg <= 0:
            raise BidonInvalidWeightError(f"Le poids doit être positif : {poids_reel_kg}")
        
        # Record the weight
        self._poids_reel_kg = Weight(poids_reel_kg)
        self._date_pesee = datetime.now()
        
        # FREEZE initial weighing timestamp - this NEVER changes
        if self._pesee_timestamp_initial is None:
            self._pesee_timestamp_initial = self._date_pesee
        
        # Check conformity
        conformity = tolerance.check_conformity(
            declared=self._poids_declare_kg.value,
            actual=self._poids_reel_kg.value,
        )
        
        self._conformity_status = conformity
        
        # Update statut - initial status is based on weight
        if conformity == ConformityStatus.CONFORMING:
            self._statut = BidonStatus.CONFORMING
            self._conformity_source = 'auto'  # Auto-detected
            # FREEZE status_at_weighing and origin if not already set
            if self._status_at_weighing is None:
                self._status_at_weighing = 'conforme'
                self._conformity_origin = 'auto'
        else:
            self._statut = BidonStatus.NON_CONFORMING
            self._conformity_source = 'auto'  # Auto-detected
            # FREEZE status_at_weighing and origin if not already set
            if self._status_at_weighing is None:
                self._status_at_weighing = 'non_conforme'
                self._conformity_origin = 'auto'
        
        self._updated_at = datetime.now()
        
        return conformity
    
    def confirm_weighing_result(
        self,
        operator_id: str,
        override_status: Optional[str] = None,
        reason: Optional[str] = None
    ) -> None:
        """
        Operator confirms or overrides weighing result
        
        Args:
            operator_id: ID of confirming operator
            override_status: Optional override ('conforme' or 'non_conforme')
            reason: Required if overriding (min 20 chars)
        
        Raises:
            ValidationError: If override without reason or reason too short
        """
        if not self.is_weighed:
            raise DomainException(f"Le bidon {self._bidon_id} n'est pas encore pesé")

        if override_status:
            # Operator is overriding the automatic result
            if not reason or len(reason.strip()) < 20:
                raise ValidationError("Une décision manuelle demande une raison d'au moins 20 caractères")
            
            # Valeurs anglaises (API) et françaises (ancien format) acceptées
            decision = override_status.lower()
            if decision not in ('conforme', 'conforming', 'non_conforme', 'non_conforming'):
                raise ValidationError(f"Décision inconnue : {override_status}")
            if self._statut not in (
                BidonStatus.CONFORMING, BidonStatus.NON_CONFORMING, BidonStatus.CONFORMING_OVERRIDE
            ):
                raise DomainException(
                    f"Le bidon {self._bidon_id} est déjà rangé ou sorti : décision impossible"
                )
            
            if decision in ('conforme', 'conforming'):
                self._conformity_status = ConformityStatus.CONFORMING
                self._statut = BidonStatus.CONFORMING
                self._conformity_source = 'validation_manuelle'
            else:
                self._conformity_status = ConformityStatus.NON_CONFORMING
                self._statut = BidonStatus.NON_CONFORMING
                self._conformity_source = 'rejet_manuel'
            
            self._conformity_reason = reason.strip()
        else:
            # Operator accepts automatic result
            # Preserve any prior manual decision; only set to 'auto' when no manual source exists
            if self._conformity_source in ('rejet_manuel', 'validation_manuelle'):
                # Keep existing manual source and reason
                pass
            else:
                # Default to automatic confirmation when no prior manual override
                self._conformity_source = 'auto'
                self._conformity_reason = None
        
        self._confirmation_operator_id = operator_id
        self._confirmation_timestamp = datetime.now()
        self._updated_at = datetime.now()
    
    def assign_zone(self, zone_id: str) -> None:
        """
        Assign bidon to a storage zone
        
        Business Rule: Can only assign conforme bidons to zones
        """
        if not self.is_conforme:
            raise DomainException(f"Bidon non conforme, rangement refusé : {self._bidon_id}")
        
        self._zone_id = zone_id
        self._statut = BidonStatus.IN_STOCK
        if self.date_placement is None:
            self.date_placement = datetime.now()
        self._updated_at = datetime.now()
    
    def set_qr_code_path(self, path: str) -> None:
        """Store path to generated QR code"""
        self._qr_code_path = path
        self._updated_at = datetime.now()
    
    def override_conformity(self, reason: str) -> None:
        """
        Operator manually accepts non-conforme bidon
        
        Business Rule: Must have justification (reason)
        """
        if not reason or len(reason.strip()) == 0:
            raise DomainException("Override requires justification reason")
        
        self._conformity_status = ConformityStatus.CONFORMING
        self._statut = BidonStatus.CONFORMING_OVERRIDE
        self._conformity_reason = reason.strip()
        self._updated_at = datetime.now()
    
    def reject(self) -> None:
        """Mark bidon as rejected (sent back to supplier) and free its place"""
        self._statut = BidonStatus.REJECTED
        self.last_zone_id = self._zone_id or self.last_zone_id
        self._zone_id = None
        self._updated_at = datetime.now()
    
    def mark_damaged(self) -> None:
        """Mark bidon as damaged"""
        self._statut = BidonStatus.DAMAGED
        self.last_zone_id = self._zone_id or self.last_zone_id
        self._zone_id = None  # Remove from zone
        self.kanban_status = None
        self.date_dommage = datetime.now()
        self._updated_at = datetime.now()

    def mark_exited(self) -> None:
        """Mark bidon as exited warehouse"""
        self._statut = BidonStatus.EXITED
        self.last_zone_id = self._zone_id or self.last_zone_id
        self._zone_id = None  # Remove from zone
        self.kanban_status = "exited"
        self.date_sortie = datetime.now()
        self.kanban_updated_at = self.date_sortie
        self._updated_at = datetime.now()
    
    def relocate_zone(self, new_zone_id: str) -> None:
        """Move bidon to different zone"""
        if self._statut != BidonStatus.IN_STOCK:
            raise DomainException(f"Le bidon {self._bidon_id} n'est pas en stock : déplacement impossible")
        
        self._zone_id = new_zone_id
        self._updated_at = datetime.now()
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def to_dict(self) -> dict:
        """Convert to dictionary for API response"""
        return {
            "bidon_id": self._bidon_id,
            "bl_id": self._bl_id,
            "cmd_id": self._cmd_id,
            "poids_declare_kg": self.poids_declare_kg,
            "poids_reel_kg": self.poids_reel_kg,
            "offset_kg": self.offset_kg,
            "offset_percent": self.offset_percent,
            "statut": self._statut.value,
            "conformity_status": self._conformity_status.value if self._conformity_status else None,
            "zone_id": self._zone_id,
            "is_conforme": self.is_conforme,
            "date_pesee": self._date_pesee.isoformat() if self._date_pesee else None,
            "qr_code_path": self._qr_code_path,
        }
    
    def __repr__(self) -> str:
        return f"Bidon(id={self._bidon_id}, status={self._statut.value}, conforme={self.is_conforme})"
