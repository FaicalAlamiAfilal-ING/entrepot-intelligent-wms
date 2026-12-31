"""
Use Case: Process Kanban

Sortie Workflow - Phase 1

Flow:
1. Workshop requests oil (kg)
2. Convert kg to a whole number of bidons (rounded up)
3. Create Kanban entity
4. Publish event
"""

from uuid import uuid4

from src.domain.entities.kanban import Kanban, KanbanStatus
from src.domain.events.all_events import KanbanCreatedEvent
from src.shared.exceptions import ValidationError


class ProcessKanbanUseCase:
    """Process Kanban request (atelier requesting oil)"""
    
    def __init__(self, event_bus):
        self.event_bus = event_bus
    
    def execute(self, department_name: str, quantity_kg: float) -> dict:
        """Create Kanban from department request"""
        if quantity_kg <= 0:
            raise ValidationError("La quantité doit être positive")
        if not department_name or not department_name.strip():
            raise ValidationError("Le nom de l'atelier est obligatoire")
        
        kanban = Kanban(
            kanban_id=f"KANBAN-{uuid4().hex[:8].upper()}",
            quantity_kg=quantity_kg,
            atelier_name=department_name.strip()
        )
        self.event_bus.publish(KanbanCreatedEvent(kanban_id=kanban.kanban_id, quantity_kg=quantity_kg))
        
        return {
            "kanban_id": kanban.kanban_id,
            "department_name": kanban.atelier_name,
            "quantity_kg_requested": quantity_kg,
            "bidon_count_needed": kanban.bidons_needed,
            "quantity_kg_allocated": kanban.actual_quantity_kg,
            "status": KanbanStatus.PENDING_SELECTION.value,
            "created_at": kanban.created_at.isoformat()
        }