"""
AlertRepositoryImpl - Alert (Sensor Anomalies) Persistence Implementation
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from src.domain.entities.alert import Alert, AlertSeverity
from src.shared.constants import AlertStatus, AlertType
from src.domain.repositories.alert_repository import AlertRepository
from src.infrastructure.persistence.sqlalchemy.models import AlertModel


class AlertRepositoryImpl(AlertRepository):
    """Alert database access implementation"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def _to_entity(self, model: AlertModel) -> Alert:
        """Convert AlertModel to Alert entity"""
        if not model:
            return None
        
        # Domain Alert signature: (alert_id, alert_type, zone_id, sensor_value, threshold_min, threshold_max, severity)
        alert = Alert(
            alert_id=model.alert_id,
            alert_type=AlertType(model.alert_type) if model.alert_type in AlertType._value2member_map_ else model.alert_type,
            zone_id=model.zone_id,
            sensor_value=model.sensor_value if model.sensor_value is not None else 0.0,
            threshold_min=model.threshold_min,
            threshold_max=model.threshold_max,
            severity=AlertSeverity(model.severity) if model.severity else AlertSeverity.MEDIUM,
        )

        # Map persisted fields (use private attrs since properties are read-only)
        alert._status = AlertStatus(model.statut) if model.statut else AlertStatus.OPEN
        # Optional message not present in domain: attach dynamically for read side
        setattr(alert, "_message", model.message)
        alert._created_at = model.date_created or datetime.now()
        alert._resolved_at = model.date_resolved
        # Optional operator / resolution note
        setattr(alert, "_operator_id", model.operator_id)
        alert._resolution_note = model.resolution_action
        
        return alert
    
    def _to_model(self, alert: Alert) -> AlertModel:
        """Convert Alert entity to AlertModel"""
        model = AlertModel()
        model.alert_id = alert.alert_id
        model.zone_id = alert.zone_id
        model.alert_type = getattr(alert.alert_type, "value", alert.alert_type)
        model.severity = alert.severity.value if hasattr(alert.severity, 'value') else str(alert.severity)
        model.message = getattr(alert, "_message", None)
        model.sensor_value = alert.sensor_value
        model.threshold_min = alert.threshold_min
        model.threshold_max = alert.threshold_max
        model.statut = alert.status.value if hasattr(alert.status, 'value') else str(alert.status)
        model.operator_id = getattr(alert, "_operator_id", None)
        model.resolution_action = alert.resolution_note
        model.date_created = alert.created_at
        model.date_resolved = alert.resolved_at
        
        return model
    
    def save(self, alert: Alert) -> Alert:
        """Persist an alert to database"""
        model = self._to_model(alert)
        
        existing = self.session.query(AlertModel).filter_by(alert_id=alert.alert_id).first()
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

    def get_by_id(self, alert_id: str) -> Optional[Alert]:
        """Retrieve alert by ID"""
        model = self.session.query(AlertModel).filter_by(alert_id=alert_id).first()
        return self._to_entity(model) if model else None
    
    def find_by_zone(self, zone_id: str) -> List[Alert]:
        """Find all alerts for a specific zone"""
        models = self.session.query(AlertModel).filter_by(zone_id=zone_id).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_status(self, status: AlertStatus) -> List[Alert]:
        """Find alerts by status"""
        status_str = status.value if hasattr(status, 'value') else str(status)
        models = self.session.query(AlertModel).filter_by(statut=status_str).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_severity(self, severity: AlertSeverity) -> List[Alert]:
        """Find alerts by severity level"""
        severity_str = severity.value if hasattr(severity, 'value') else str(severity)
        models = self.session.query(AlertModel).filter_by(severity=severity_str).all()
        return [self._to_entity(m) for m in models]
    
    def find_open_alerts(self) -> List[Alert]:
        """Find all currently open alerts"""
        models = self.session.query(AlertModel).filter(
            AlertModel.statut.in_([AlertStatus.OPEN.value, AlertStatus.ACKNOWLEDGED.value])
        ).order_by(AlertModel.date_created.desc()).all()
        return [self._to_entity(m) for m in models]
    
    def find_open_for(self, zone_id: str, alert_type: str) -> Optional[Alert]:
        """Active alert of the same type in the same zone, if any (avoids duplicates)"""
        model = self.session.query(AlertModel).filter(
            AlertModel.zone_id == zone_id,
            AlertModel.alert_type == getattr(alert_type, "value", alert_type),
            AlertModel.statut.in_([AlertStatus.OPEN.value, AlertStatus.ACKNOWLEDGED.value])
        ).first()
        return self._to_entity(model) if model else None
    
    def find_recent(self, limit: int = 50) -> List[Alert]:
        """Latest alerts, whatever their status"""
        models = self.session.query(AlertModel).order_by(
            AlertModel.date_created.desc()
        ).limit(limit).all()
        return [self._to_entity(m) for m in models]
    
    def find_critical_alerts(self) -> List[Alert]:
        """Find all CRITICAL severity alerts"""
        models = self.session.query(AlertModel).filter_by(
            severity=AlertSeverity.CRITICAL.value
        ).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_date_range(self, start_date: datetime, end_date: datetime) -> List[Alert]:
        """Find alerts within a date range"""
        models = self.session.query(AlertModel).filter(
            AlertModel.date_created >= start_date,
            AlertModel.date_created <= end_date
        ).all()
        return [self._to_entity(m) for m in models]
    
    def update_status(self, alert_id: str, new_status: AlertStatus) -> bool:
        """Update alert status"""
        model = self.session.query(AlertModel).filter_by(alert_id=alert_id).first()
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

    def acknowledge(self, alert_id: str, operator_id: str) -> bool:
        """Acknowledge an alert"""
        model = self.session.query(AlertModel).filter_by(alert_id=alert_id).first()
        if not model:
            return False
        
        model.statut = AlertStatus.ACKNOWLEDGED.value
        model.operator_id = operator_id
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def resolve(self, alert_id: str, operator_id: str, resolution_action: str) -> bool:
        """Resolve an alert"""
        model = self.session.query(AlertModel).filter_by(alert_id=alert_id).first()
        if not model:
            return False
        
        model.statut = AlertStatus.RESOLVED.value
        model.operator_id = operator_id
        model.resolution_action = resolution_action
        model.date_resolved = datetime.now()
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def count_open_alerts(self) -> int:
        """Count total open/acknowledged alerts"""
        return self.session.query(AlertModel).filter(
            AlertModel.statut.in_([AlertStatus.OPEN.value, AlertStatus.ACKNOWLEDGED.value])
        ).count()
    
    def count_critical_alerts(self) -> int:
        """Count total critical alerts"""
        return self.session.query(AlertModel).filter_by(
            severity=AlertSeverity.CRITICAL.value
        ).count()
