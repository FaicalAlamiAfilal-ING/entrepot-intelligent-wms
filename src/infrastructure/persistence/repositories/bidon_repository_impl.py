"""
BidonRepositoryImpl - Bidon Persistence Implementation

Maps between Bidon domain entities and BidonModel ORM objects.
Handles all database operations for bidons.
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc, and_

from src.domain.entities.bidon import Bidon, BidonStatus
from src.domain.repositories.bidon_repository import BidonRepository
from src.domain.value_objects import Weight
from src.infrastructure.persistence.sqlalchemy.models import BidonModel, CommandeModel
from src.shared.constants import ConformityStatus, PHYSICAL_STATUSES
from src.shared.exceptions import NotFoundError


class BidonRepositoryImpl(BidonRepository):
    """Bidon database access implementation"""
    
    # Champs copiés tels quels entre la base et l'entité
    DIRECT_FIELDS = (
        "date_placement", "kanban_status", "kanban_updated_at", "last_zone_id",
        "date_sortie", "sortie_operator_id",
        "damage_reason", "date_dommage", "damage_operator_id",
    )
    
    def __init__(self, session: Session):
        """Initialize with database session"""
        self.session = session
    
    # =========================================================================
    # HELPER: Convert Model ↔ Entity
    # =========================================================================
    
    def _to_entity(self, model: BidonModel) -> Bidon:
        """Convert BidonModel to Bidon entity"""
        if not model:
            return None
        
        bidon = Bidon(
            bidon_id=model.bidon_id,
            bl_id=model.bl_id,
            cmd_id=model.commande_id,
            poids_declare_kg=model.poids_declare_kg,
            sequence=model.sequence if hasattr(model, 'sequence') else 1
        )
        
        # Set read-only fields
        if model.poids_reel_kg:
            bidon._poids_reel_kg = Weight(model.poids_reel_kg)

        # Map persisted status to domain enum with fallback for legacy values
        if model.statut:
            try:
                bidon._statut = BidonStatus(model.statut)
            except ValueError:
                # Legacy status now merged into endommage/sorti
                if model.statut == "sorti_endommage":
                    bidon._statut = BidonStatus.EXITED
                else:
                    bidon._statut = BidonStatus.PENDING_WEIGHING
        else:
            bidon._statut = BidonStatus.PENDING_WEIGHING
        bidon._zone_id = model.zone_id
        bidon._date_pesee = model.date_pesee
        # Map frozen audit fields that never change after first weighing
        bidon._pesee_timestamp_initial = getattr(model, 'pesee_timestamp_initial', None)
        bidon._status_at_weighing = getattr(model, 'status_at_weighing', None)
        bidon._conformity_origin = getattr(model, 'conformity_origin', None)
        bidon._qr_code_path = model.qr_code_path
        bidon._created_at = model.date_creation or datetime.now()
        bidon._updated_at = model.last_updated or datetime.now()
        
        # Set conformity if available
        if model.est_conforme is not None:
            bidon._conformity_status = (
                ConformityStatus.CONFORMING if model.est_conforme
                else ConformityStatus.NON_CONFORMING
            )
        
        # Set confirmation fields (log timestamp, status, source, reason)
        bidon._conformity_source = model.conformity_source
        bidon._conformity_reason = model.conformity_reason
        bidon._confirmation_operator_id = model.confirmation_operator_id
        bidon._confirmation_timestamp = model.confirmation_timestamp
        # Keep pesee_timestamp logged (same as date_pesee)
        bidon._pesee_timestamp = model.date_pesee
        
        # Set placement fields
        bidon._placement_operator_id = model.placement_operator_id
        bidon._placement_timestamp = model.placement_timestamp
        
        for field in self.DIRECT_FIELDS:
            setattr(bidon, field, getattr(model, field))
        
        # If Commande is loaded, surface bc_reference separately (keep cmd_id intact)
        if hasattr(model, "commande") and model.commande is not None:
            cmd_ref = getattr(model.commande, "bc_reference", None)
            if cmd_ref:
                bidon._bc_reference = cmd_ref
        
        return bidon
    
    def _to_model(self, bidon: Bidon) -> BidonModel:
        """Convert Bidon entity to BidonModel"""
        model = BidonModel()
        model.bidon_id = bidon.bidon_id
        model.bl_id = bidon.bl_id
        model.commande_id = bidon.cmd_id
        model.poids_declare_kg = bidon.poids_declare_kg
        model.poids_reel_kg = bidon.poids_reel_kg
        model.zone_id = bidon.zone_id
        model.statut = bidon.statut.value if hasattr(bidon.statut, 'value') else str(bidon.statut)
        model.qr_code_path = bidon.qr_code_path
        model.date_creation = bidon._created_at if hasattr(bidon, '_created_at') else datetime.now()
        model.date_pesee = bidon.date_pesee
        # Map frozen audit fields
        if hasattr(bidon, '_pesee_timestamp_initial'):
            model.pesee_timestamp_initial = bidon._pesee_timestamp_initial
        if hasattr(bidon, '_status_at_weighing'):
            model.status_at_weighing = bidon._status_at_weighing
        if hasattr(bidon, '_conformity_origin'):
            model.conformity_origin = bidon._conformity_origin
        model.last_updated = datetime.now()
        
        # Set conformity if known
        if bidon.conformity_status:
            model.est_conforme = bidon.conformity_status == ConformityStatus.CONFORMING
        
        # Set confirmation fields
        model.conformity_source = bidon.conformity_source
        model.conformity_reason = bidon.conformity_reason
        model.confirmation_operator_id = bidon.confirmation_operator_id
        model.confirmation_timestamp = bidon.confirmation_timestamp
        
        # Set placement fields
        model.placement_operator_id = bidon.placement_operator_id
        model.placement_timestamp = bidon.placement_timestamp
        
        model.offset_kg = bidon.offset_kg
        for field in self.DIRECT_FIELDS:
            setattr(model, field, getattr(bidon, field))
        
        return model
    
    # =========================================================================
    # CRUD OPERATIONS
    # =========================================================================
    
    def save(self, bidon: Bidon) -> Bidon:
        """
        Persist a bidon to database and commit immediately.
        Creates new record or updates existing.
        Use stage() instead when batching multiple saves in one transaction.
        """
        model = self._to_model(bidon)

        existing = self.session.query(BidonModel).filter_by(bidon_id=bidon.bidon_id).first()
        if existing:
            for key, value in model.__dict__.items():
                if not key.startswith('_'):
                    setattr(existing, key, value)
            self.session.merge(existing)
            try:
                self.session.commit()
            except Exception:
                self.session.rollback()
                raise
            return self._to_entity(existing)   # CORR-05: return refreshed DB record
        else:
            self.session.add(model)
            try:
                self.session.commit()
            except Exception:
                self.session.rollback()
                raise
            return self._to_entity(model)

    def stage(self, bidon: Bidon) -> None:
        """
        Add a bidon to the session WITHOUT committing.
        Use this when creating multiple bidons in one atomic transaction —
        call stage() for each bidon, then commit once in the caller.
        Rolls back automatically if the caller's commit raises an exception.
        """
        model = self._to_model(bidon)
        existing = self.session.query(BidonModel).filter_by(bidon_id=bidon.bidon_id).first()
        if existing:
            for key, value in model.__dict__.items():
                if not key.startswith('_'):
                    setattr(existing, key, value)
            self.session.merge(existing)
        else:
            self.session.add(model)
    
    def get_by_id(self, bidon_id: str) -> Optional[Bidon]:
        """Retrieve bidon by ID"""
        model = self.session.query(BidonModel).filter_by(bidon_id=bidon_id).first()
        return self._to_entity(model) if model else None
    
    def find_all(self) -> List[Bidon]:
        """Retrieve all bidons in database"""
        models = self.session.query(BidonModel).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_commande(self, cmd_id: str) -> List[Bidon]:
        """Find all bidons for a specific commande"""
        models = self.session.query(BidonModel).filter_by(commande_id=cmd_id).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_bl(self, bl_id: str) -> List[Bidon]:
        """Find all bidons for a specific BL"""
        models = self.session.query(BidonModel).filter_by(bl_id=bl_id).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_zone(self, zone_id: str) -> List[Bidon]:
        """Find all bidons physically present in a zone (exited or damaged ones are ignored)"""
        models = self._in_zone(zone_id).all()
        return [self._to_entity(m) for m in models]
    
    def _in_zone(self, zone_id: str):
        return self.session.query(BidonModel).filter(
            BidonModel.zone_id == zone_id,
            BidonModel.statut.in_([s.value for s in PHYSICAL_STATUSES])
        )
    
    def find_by_zone_and_status(self, zone_id: str, status: BidonStatus) -> List[Bidon]:
        """Find bidons of a zone having a given status"""
        return self._filter_by(zone_id=zone_id, statut=getattr(status, 'value', status))
    
    def find_by_commande_and_status(self, cmd_id: str, status: BidonStatus) -> List[Bidon]:
        """Find bidons of an order having a given status"""
        return self._filter_by(commande_id=cmd_id, statut=getattr(status, 'value', status))
    
    def _filter_by(self, **criteria) -> List[Bidon]:
        models = self.session.query(BidonModel).filter_by(**criteria).order_by(BidonModel.bidon_id).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_ids(self, bidon_ids: List[str]) -> List[Bidon]:
        """Find several bidons at once"""
        models = self.session.query(BidonModel).filter(BidonModel.bidon_id.in_(bidon_ids)).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_status(self, status: BidonStatus) -> List[Bidon]:
        """Find all bidons with a specific status"""
        status_str = status.value if hasattr(status, 'value') else str(status)
        models = self.session.query(BidonModel).filter_by(statut=status_str).all()
        return [self._to_entity(m) for m in models]
    
    def find_conforme_by_date(self, oldest_first: bool = True) -> List[Bidon]:
        """Find all CONFORMING bidons in stock, in FIFO order"""
        from src.domain.services.fifo_selector import FIFOSelector
        
        models = self.session.query(BidonModel).filter(
            and_(
                BidonModel.statut == BidonStatus.IN_STOCK.value,
                BidonModel.est_conforme.is_(True)
            )
        ).all()
        bidons = FIFOSelector.sort_bidons([self._to_entity(m) for m in models])
        return bidons if oldest_first else bidons[::-1]
    
    def find_conforme_in_stock(self, oldest_first: bool = True) -> List[Bidon]:
        """Alias of find_conforme_by_date"""
        return self.find_conforme_by_date(oldest_first)
    
    def find_in_stock(self) -> List[Bidon]:
        """Find all bidons currently IN_STOCK"""
        models = self.session.query(BidonModel).filter_by(
            statut=BidonStatus.IN_STOCK.value
        ).all()
        return [self._to_entity(m) for m in models]
    
    def find_waiting_weighing(self) -> List[Bidon]:
        """Find all bidons waiting to be weighed"""
        models = self.session.query(BidonModel).filter_by(
            statut=BidonStatus.PENDING_WEIGHING.value
        ).all()
        return [self._to_entity(m) for m in models]
    
    def find_waiting_placement(self) -> List[Bidon]:
        """Find all bidons waiting to be placed in a zone"""
        models = self.session.query(BidonModel).filter_by(
            statut=BidonStatus.CONFORMING.value
        ).all()
        return [self._to_entity(m) for m in models]
    
    def find_non_conformes(self) -> List[Bidon]:
        """Find all non-conformes NOT in Z07 yet"""
        models = self.session.query(BidonModel).filter_by(
            statut=BidonStatus.NON_CONFORMING.value
        ).all()
        return [self._to_entity(m) for m in models]
    
    def update_status(self, bidon_id: str, new_status: BidonStatus) -> bool:
        """Update bidon status in database"""
        model = self.session.query(BidonModel).filter_by(bidon_id=bidon_id).first()
        if not model:
            return False
        
        status_str = new_status.value if hasattr(new_status, 'value') else str(new_status)
        model.statut = status_str
        model.last_updated = datetime.now()
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def update_zone(self, bidon_id: str, zone_id: Optional[str]) -> bool:
        """Move a bidon. Its entry date in stock is kept (needed for FIFO)."""
        model = self.session.query(BidonModel).filter_by(bidon_id=bidon_id).first()
        if not model:
            return False
        
        model.zone_id = zone_id
        if zone_id and model.date_placement is None:
            model.date_placement = model.placement_timestamp or datetime.now()
        model.last_updated = datetime.now()
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def count_by_status(self, status: BidonStatus) -> int:
        """Count bidons with a specific status"""
        status_str = status.value if hasattr(status, 'value') else str(status)
        return self.session.query(BidonModel).filter_by(statut=status_str).count()
    
    def count_in_zone(self, zone_id: str) -> int:
        """Count bidons physically present in a zone"""
        return self._in_zone(zone_id).count()
