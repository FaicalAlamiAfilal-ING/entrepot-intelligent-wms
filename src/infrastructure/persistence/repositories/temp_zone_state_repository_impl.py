"""
TempZoneStateRepositoryImpl - Persistence for temporary zone lifecycle (Z00 timebox)
"""
from typing import Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from src.infrastructure.persistence.sqlalchemy.models import TempZoneStateModel
from src.shared.constants import TEMP_ZONE_BASE_MINUTES, TEMP_ZONE_EXTENSION_MINUTES, TEMP_ZONE_MAX_EXTENSIONS


class TempZoneStateRepositoryImpl:
    def __init__(self, session: Session):
        self.session = session

    def get(self, zone_id: str) -> Optional[TempZoneStateModel]:
        return self.session.query(TempZoneStateModel).filter_by(zone_id=zone_id).first()

    def create_or_reset(
        self,
        zone_id: str,
        original_zone_id: str,
        created_for_alert_id: Optional[str],
        base_minutes: int = TEMP_ZONE_BASE_MINUTES,
        extensions_limit: int = TEMP_ZONE_MAX_EXTENSIONS,
    ) -> TempZoneStateModel:
        expires_at = datetime.now() + timedelta(minutes=base_minutes)
        existing = self.get(zone_id)
        if existing:
            existing.original_zone_id = original_zone_id
            existing.created_for_alert_id = created_for_alert_id
            existing.expires_at = expires_at
            existing.extensions_used = 0
            existing.extensions_limit = extensions_limit
            existing.temp_status = "ACTIVE"
            self.session.merge(existing)
            try:
                self.session.commit()
            except Exception:
                self.session.rollback()
                raise
            self.session.refresh(existing)
            return existing
        state = TempZoneStateModel(
            zone_id=zone_id,
            original_zone_id=original_zone_id,
            created_for_alert_id=created_for_alert_id,
            expires_at=expires_at,
            extensions_used=0,
            extensions_limit=extensions_limit,
            temp_status="ACTIVE",
        )
        self.session.add(state)
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        self.session.refresh(state)
        return state

    def extend(self, zone_id: str, minutes: int = TEMP_ZONE_EXTENSION_MINUTES) -> Optional[TempZoneStateModel]:
        state = self.get(zone_id)
        if not state:
            return None
        if state.temp_status != "ACTIVE":
            return state
        if state.extensions_used >= (state.extensions_limit or 0):
            return state
        # Si le temps est déjà écoulé, la minute est comptée à partir de maintenant
        state.expires_at = max(state.expires_at or datetime.now(), datetime.now()) + timedelta(minutes=minutes)
        state.extensions_used += 1
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        self.session.refresh(state)
        return state

    def resolve(self, zone_id: str) -> bool:
        state = self.get(zone_id)
        if not state:
            return False
        state.temp_status = "RESOLVED"
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
