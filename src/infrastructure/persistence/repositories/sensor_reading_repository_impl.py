"""
SensorReadingRepositoryImpl - Persistence for SensorDataModel (history queries)
"""
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from src.infrastructure.persistence.sqlalchemy.models import SensorDataModel
from src.shared.utils import generate_uuid


class SensorReadingRepositoryImpl:
    """Lightweight repository for sensor readings (no domain entity needed).
    Provides write + history queries for dashboard.
    """

    def __init__(self, session: Session):
        self.session = session

    def save_reading(
        self,
        zone_id: str,
        temperature_c: float,
        humidity_percent: float,
        luminosity_lux: float,
        timestamp: Optional[datetime] = None,
    ) -> str:
        model = SensorDataModel(
            sensor_id=generate_uuid(),
            zone_id=zone_id,
            temperature_celsius=temperature_c,
            humidity_percent=humidity_percent,
            luminosity_lux=luminosity_lux,
            timestamp=timestamp or datetime.now(),
        )
        self.session.add(model)
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        # SensorDataModel uses sensor_id as primary key; expose it for callers
        return model.sensor_id

    def history_by_zone(
        self,
        zone_id: str,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        limit: int = 200,
    ) -> List[SensorDataModel]:
        q = self.session.query(SensorDataModel).filter_by(zone_id=zone_id)
        if start:
            q = q.filter(SensorDataModel.timestamp >= start)
        if end:
            q = q.filter(SensorDataModel.timestamp <= end)
        q = q.order_by(SensorDataModel.timestamp.desc()).limit(limit)
        return list(q.all())
