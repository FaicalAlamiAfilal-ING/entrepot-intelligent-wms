"""
Kanban Entity - Represents atelier request for oil (for Sortie workflow)

Business Logic:
- Atelier requests oil quantity (kg)
- System calculates bidon count needed
- FIFO selection determines which bidons exit
- Track kanban status from creation to completion
"""

from enum import Enum
from datetime import datetime
from typing import Optional, List


class KanbanStatus(str, Enum):
    """Kanban request states"""
    CREATED = "created"           # Request created
    PENDING_SELECTION = "pending_selection"  # Waiting for FIFO selection
    SELECTED = "selected"         # Bidons selected for exit
    CONFIRMED = "confirmed"       # Operator approved
    COMPLETED = "completed"       # All bidons exited


class Kanban:
    """
    Represents atelier request for oil.

    Business Logic:
    - Atelier sends request: "I need 60kg"
    - System calculates: 60kg / 30kg = 2 bidons needed
    - Use FIFO to select 2 oldest bidons
    - Show to operator for confirmation
    - Operator confirms -> bidons exit warehouse
    """

    def __init__(
        self,
        kanban_id: str,
        quantity_kg: float,
        atelier_name: str = "Default Atelier",
        bidon_weight_kg: float = 30.0
    ):
        import math

        self._kanban_id = kanban_id
        self._quantity_kg = quantity_kg
        self._atelier_name = atelier_name
        self._bidon_weight_kg = bidon_weight_kg
        self._bidons_needed = math.ceil(quantity_kg / bidon_weight_kg)
        self._actual_quantity_kg = self._bidons_needed * bidon_weight_kg
        self._selected_bidon_ids: List[str] = []
        self._status = KanbanStatus.CREATED
        self._created_at = datetime.now()
        self._confirmed_at: Optional[datetime] = None
        self._completed_at: Optional[datetime] = None

    # Properties
    @property
    def kanban_id(self) -> str:
        return self._kanban_id

    @property
    def quantity_kg(self) -> float:
        return self._quantity_kg

    @property
    def atelier_name(self) -> str:
        return self._atelier_name

    @property
    def bidon_weight_kg(self) -> float:
        return self._bidon_weight_kg

    @property
    def bidons_needed(self) -> int:
        return self._bidons_needed

    @property
    def actual_quantity_kg(self) -> float:
        return self._actual_quantity_kg

    @property
    def selected_bidon_ids(self) -> List[str]:
        return self._selected_bidon_ids.copy()

    @property
    def status(self) -> KanbanStatus:
        return self._status

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def confirmed_at(self) -> Optional[datetime]:
        return self._confirmed_at

    @property
    def completed_at(self) -> Optional[datetime]:
        return self._completed_at

    # Business methods
    def set_selected_bidons(self, bidon_ids: list) -> None:
        """Set which bidons will exit"""
        if len(bidon_ids) != self._bidons_needed:
            raise ValueError(
                f"Expected {self._bidons_needed} bidons, got {len(bidon_ids)}"
            )
        self._selected_bidon_ids = list(bidon_ids)
        self._status = KanbanStatus.SELECTED

    def confirm(self) -> None:
        """Operator confirms this kanban"""
        if self._status != KanbanStatus.SELECTED:
            raise ValueError(
                f"Cannot confirm kanban in status {self._status}"
            )
        self._status = KanbanStatus.CONFIRMED
        self._confirmed_at = datetime.now()

    def mark_completed(self) -> None:
        """All bidons exited"""
        self._status = KanbanStatus.COMPLETED
        self._completed_at = datetime.now()
