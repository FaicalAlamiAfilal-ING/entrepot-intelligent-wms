"""
CommandeRepositoryImpl - Commande (Purchase Order) Persistence Implementation
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from src.domain.entities.commande import Commande, CommandeStatus
from src.domain.repositories.commande_repository import CommandeRepository
from src.infrastructure.persistence.sqlalchemy.models import CommandeModel


class CommandeRepositoryImpl(CommandeRepository):
    """Commande database access implementation"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def _to_entity(self, model: CommandeModel) -> Commande:
        """Convert CommandeModel to Commande entity"""
        if not model:
            return None
        
        commande = Commande(
            commande_id=model.commande_id,
            bc_reference=model.bc_reference,
            qty_expected=model.quantity_expected_bidons,
            operator_id="System",
            quantity_expected_kg=model.quantity_expected_kg,
            date_souhaitee=model.date_souhaitee
        )
        
        # Set read-only fields
        if model.statut:
            try:
                commande._statut = CommandeStatus(model.statut)
            except (ValueError, KeyError):
                commande._statut = CommandeStatus.PENDING_WEIGHING
        
        if model.bl_reference:
            commande._bl_reference = model.bl_reference

        commande._created_at = model.date_creation or datetime.now()

        # Restore tracking fields from DB
        commande._qty_received_kg = model.quantity_received_kg or 0.0
        commande._qty_received_bidons = model.quantity_received_bidons or 0
        commande._qty_exited_kg = model.quantity_exited_kg or 0.0
        commande._qty_exited_bidons = model.quantity_exited_bidons or 0
        commande._date_pesee_start = model.date_pesee_start
        commande._date_pesee_end = model.date_pesee_end
        commande._date_placement_start = model.date_placement_start
        commande._date_placement_end = model.date_placement_end
        commande._date_completion = model.date_completion

        return commande
    
    def _to_model(self, commande: Commande) -> CommandeModel:
        """Convert Commande entity to CommandeModel"""
        model = CommandeModel()
        model.commande_id = commande.commande_id
        model.bc_reference = commande.bc_reference
        model.quantity_expected_kg = commande.quantity_expected_kg
        model.quantity_expected_bidons = commande.qty_expected
        model.statut = commande.statut.value if hasattr(commande.statut, 'value') else str(commande.statut)
        model.date_creation = commande._created_at
        model.date_souhaitee = commande.date_souhaitee
        model.bl_reference = commande.bl_reference

        # Write tracking fields back to DB
        model.quantity_received_kg = commande._qty_received_kg
        model.quantity_received_bidons = commande._qty_received_bidons
        model.quantity_exited_kg = commande._qty_exited_kg
        model.quantity_exited_bidons = commande._qty_exited_bidons
        model.date_pesee_start = commande._date_pesee_start
        model.date_pesee_end = commande._date_pesee_end
        model.date_placement_start = commande._date_placement_start
        model.date_placement_end = commande._date_placement_end
        model.date_completion = commande._date_completion

        return model
    
    def save(self, commande: Commande) -> Commande:
        """Persist a commande to database"""
        model = self._to_model(commande)
        
        existing = self.session.query(CommandeModel).filter_by(commande_id=commande.commande_id).first()
        if existing:
            for key, value in model.__dict__.items():
                if not key.startswith('_'):
                    setattr(existing, key, value)
            self.session.merge(existing)
        else:
            self.session.add(model)
        
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return self._to_entity(model)

    def get_by_id(self, cmd_id: str) -> Optional[Commande]:
        """Retrieve commande by ID"""
        model = self.session.query(CommandeModel).filter_by(commande_id=cmd_id).first()
        return self._to_entity(model) if model else None
    
    def find_by_status(self, status: CommandeStatus) -> List[Commande]:
        """Find all commandes with a specific status"""
        status_str = status.value if hasattr(status, 'value') else str(status)
        models = self.session.query(CommandeModel).filter_by(statut=status_str).all()
        return [self._to_entity(m) for m in models]

    def find_by_statuses(self, statuses: List[CommandeStatus]) -> List[Commande]:
        """
        PERF-03 FIX: Find commandes whose status is in the given set using a
        SQL IN clause.  The previous pattern (get_all + Python filter) fetched
        every row in the commandes table and then discarded most of them in
        application memory — O(N) rows over the wire for a result that is
        typically O(1-few) rows.  Using `.in_()` pushes the predicate to the
        database so only matching rows are transferred.
        """
        status_values = [
            s.value if hasattr(s, 'value') else str(s)
            for s in statuses
        ]
        models = (
            self.session.query(CommandeModel)
            .filter(CommandeModel.statut.in_(status_values))
            .all()
        )
        return [self._to_entity(m) for m in models]
    
    def find_pending(self) -> List[Commande]:
        """Find all commandes pending (EN_COURS status)"""
        models = self.session.query(CommandeModel).filter_by(
            statut=CommandeStatus.PENDING_WEIGHING.value
        ).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_date_range(self, start_date: datetime, end_date: datetime) -> List[Commande]:
        """Find commandes within a date range"""
        models = self.session.query(CommandeModel).filter(
            CommandeModel.date_creation >= start_date,
            CommandeModel.date_creation <= end_date
        ).all()
        return [self._to_entity(m) for m in models]
    
    def update_status(self, cmd_id: str, new_status: CommandeStatus) -> bool:
        """Update commande status"""
        model = self.session.query(CommandeModel).filter_by(commande_id=cmd_id).first()
        if not model:
            return False
        
        status_str = new_status.value if hasattr(new_status, 'value') else str(new_status)
        model.statut = status_str
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True

    def increment_received_quantity(self, cmd_id: str, quantity_kg: float) -> bool:
        """Increment the received quantity for a commande"""
        model = self.session.query(CommandeModel).filter_by(commande_id=cmd_id).first()
        if not model:
            return False
        
        model.quantity_received_kg = (model.quantity_received_kg or 0) + quantity_kg
        model.quantity_received_bidons = (model.quantity_received_bidons or 0) + 1
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def count_bidons(self, cmd_id: str) -> int:
        """Count total bidons for a commande"""
        from src.infrastructure.persistence.sqlalchemy.models import BidonModel
        return self.session.query(BidonModel).filter_by(commande_id=cmd_id).count()
    
    def get_all(self) -> List[Commande]:
        """Get all commandes"""
        models = self.session.query(CommandeModel).all()
        return [self._to_entity(m) for m in models]
