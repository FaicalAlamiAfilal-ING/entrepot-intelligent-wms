"""
ZoneRepositoryImpl - Zone (Warehouse Storage) Persistence Implementation
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from src.domain.entities.zone import Zone
from src.domain.repositories.zone_repository import ZoneRepository
from src.infrastructure.persistence.sqlalchemy.models import BidonModel, ZoneModel
from src.shared.constants import PHYSICAL_STATUSES, SPECIAL_ZONES, ZONE_CAPACITY, ZONE_LAYOUT
from sqlalchemy import func


class ZoneRepositoryImpl(ZoneRepository):
    """Zone database access implementation"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def _to_entity(self, model: ZoneModel) -> Zone:
        """Convert ZoneModel to Zone entity"""
        if not model:
            return None
        
        occupancy = model.places_occupied or 0
        if not isinstance(occupancy, int):
            occupancy = int(occupancy)
        
        zone = Zone(
            zone_id=model.zone_id,
            occupancy=occupancy,
            total_weight_kg=self._physical(
                func.coalesce(func.sum(BidonModel.poids_reel_kg), 0.0), model.zone_id
            ),
            capacity=model.places_total
        )
        
        # Set read-only fields
        zone._created_at = model.date_created or datetime.now()
        return zone
    
    def _physical(self, expression, zone_id: str):
        """Compute an SQL value over the bidons really present in a zone"""
        return self.session.query(expression).filter(
            BidonModel.zone_id == zone_id,
            BidonModel.statut.in_([s.value for s in PHYSICAL_STATUSES])
        ).scalar()
    
    def recount(self, *zone_ids: str) -> None:
        """
        Recalcule le nombre de places occupées à partir des bidons réellement
        présents. Sans argument : toutes les zones. Appelé après chaque
        mouvement pour que les compteurs ne puissent pas se décaler.
        """
        query = self.session.query(ZoneModel)
        wanted = [z for z in zone_ids if z]
        if zone_ids and not wanted:
            return
        if wanted:
            query = query.filter(ZoneModel.zone_id.in_(wanted))
        self.session.flush()  # prend en compte les mouvements pas encore enregistrés
        for model in query.all():
            model.places_occupied = self._physical(func.count(BidonModel.bidon_id), model.zone_id)
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
    
    def _to_model(self, zone: Zone) -> ZoneModel:
        """Convert Zone entity to ZoneModel"""
        model = ZoneModel()
        model.zone_id = zone.zone_id
        model.zone_name = f"Zone {zone.zone_id}"
        model.places_total = zone.capacite_max
        model.places_occupied = zone.occupancy
        model.proximity = zone.proximity
        model.date_created = zone._created_at
        model.is_red_zone = getattr(zone, '_is_red_zone', False)

        return model
    
    def save(self, zone: Zone) -> Zone:
        """Persist a zone to database"""
        model = self._to_model(zone)
        
        existing = self.session.query(ZoneModel).filter_by(zone_id=zone.zone_id).first()
        if existing:
            existing.places_occupied = model.places_occupied
            existing.proximity = model.proximity
            self.session.merge(existing)
        else:
            self.session.add(model)
        
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return self._to_entity(model)

    def get_by_id(self, zone_id: str) -> Optional[Zone]:
        """Retrieve zone by ID"""
        model = self.session.query(ZoneModel).filter_by(zone_id=zone_id).first()
        return self._to_entity(model) if model else None
    
    def initialize_zones(self) -> None:
        """
        Crée les zones manquantes : Z01 à Z06 (stockage), Z00 (temporaire) et
        Z07 (zone rouge). Peut être relancé sans risque sur une base existante.
        """
        existing = {row[0] for row in self.session.query(ZoneModel.zone_id).all()}
        names = {"Z00": "Zone temporaire Z00", "Z07": "Zone rouge Z07 (non conformes)"}

        for zone_id, config in {**ZONE_LAYOUT, **SPECIAL_ZONES}.items():
            if zone_id in existing:
                continue
            self.session.add(ZoneModel(
                zone_id=zone_id,
                zone_name=names.get(zone_id, f"Zone {zone_id}"),
                places_total=config.get("capacity", ZONE_CAPACITY),
                places_occupied=0,
                proximity=config["proximity"],
                is_red_zone=config["proximity"] == "RED_ZONE"
            ))
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise

    def get_all_zones(self) -> List[Zone]:
        """Retrieve all warehouse zones (Z00 and Z07 included)"""
        models = self.session.query(ZoneModel).order_by(ZoneModel.zone_id).all()
        return [self._to_entity(m) for m in models]
    
    def get_storage_zones(self) -> List[Zone]:
        """Retrieve Z01-Z06 only"""
        return [z for z in self.get_all_zones() if z.is_storage_zone]
    
    def get_zones_by_proximity(self, proximity: str) -> List[Zone]:
        """Get zones filtered by proximity"""
        models = self.session.query(ZoneModel).filter_by(proximity=proximity).all()
        return [self._to_entity(m) for m in models]
    
    def find_available_zones(self, min_capacity: int = 1) -> List[Zone]:
        """Find zones with available capacity"""
        models = self.session.query(ZoneModel).filter(
            ZoneModel.places_occupied < ZoneModel.places_total
        ).all()
        
        # Filter by minimum capacity
        zones = [self._to_entity(m) for m in models 
                if (m.places_total - m.places_occupied) >= min_capacity and m.zone_id in ZONE_LAYOUT]
        
        # Sort by proximity (RIGHT > MIDDLE > LEFT)
        proximity_order = {"RIGHT": 0, "MIDDLE": 1, "LEFT": 2}
        zones.sort(key=lambda z: (proximity_order.get(z.proximity, 99), -z.available_capacity))
        
        return zones
    
    def update_occupancy(self, zone_id: str, occupied_count: int) -> bool:
        """Update number of occupied places in a zone"""
        model = self.session.query(ZoneModel).filter_by(zone_id=zone_id).first()
        if not model:
            return False
        
        model.places_occupied = occupied_count
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def increment_occupancy(self, zone_id: str, count: int = 1) -> bool:
        """Increment occupancy count (add bidons)"""
        model = self.session.query(ZoneModel).filter_by(zone_id=zone_id).first()
        if not model:
            return False
        
        if model.places_occupied + count > model.places_total:
            return False  # Not enough capacity
        
        model.places_occupied += count
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True

    def decrement_occupancy(self, zone_id: str, count: int = 1) -> bool:
        """Decrement occupancy count (remove bidons)"""
        model = self.session.query(ZoneModel).filter_by(zone_id=zone_id).first()
        if not model:
            return False
        
        model.places_occupied = max(0, model.places_occupied - count)
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def get_available_capacity(self, zone_id: str) -> int:
        """Get available capacity in a zone"""
        model = self.session.query(ZoneModel).filter_by(zone_id=zone_id).first()
        if not model:
            return 0
        return max(0, model.places_total - model.places_occupied)
    
    def get_occupancy(self, zone_id: str) -> int:
        """Get current occupancy of a zone"""
        model = self.session.query(ZoneModel).filter_by(zone_id=zone_id).first()
        if not model:
            return 0
        return model.places_occupied
