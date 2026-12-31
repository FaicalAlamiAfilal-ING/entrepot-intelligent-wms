"""
Use Case: Manage Alerts

List the alerts, propose a target zone for a relocation, close an alert.
"""

from src.domain.services.zone_allocator import ZoneAllocator
from src.shared.constants import AlertStatus, BidonStatus, TEMP_ZONE_ID
from src.shared.exceptions import InvalidStatusError, NoAvailableZoneError, NotFoundError

ACTIVE = (AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED)


def get_active_alert(alert_repo, alert_id: str):
    """Return the alert, or explain why it cannot be handled"""
    alert = alert_repo.get_by_id(alert_id)
    if not alert:
        raise NotFoundError(f"Alerte {alert_id} introuvable")
    if alert.status not in ACTIVE:
        raise InvalidStatusError("Cette alerte est déjà clôturée")
    return alert


class ManageAlertsUseCase:
    def __init__(self, alert_repo, zone_repo, bidon_repo, temp_state_repo):
        self.alert_repo = alert_repo
        self.zone_repo = zone_repo
        self.bidon_repo = bidon_repo
        self.temp_state_repo = temp_state_repo
    
    def _evacuated_alert_id(self):
        """Alert whose bidons are currently sheltered in Z00"""
        state = self.temp_state_repo.get(TEMP_ZONE_ID)
        return state.created_for_alert_id if state and state.temp_status == "ACTIVE" else None
    
    def list(self, active_only: bool = True, limit: int = 50) -> dict:
        alerts = self.alert_repo.find_open_alerts() if active_only else self.alert_repo.find_recent(limit)
        evacuated = self._evacuated_alert_id()
        return {
            "count": len(alerts),
            "alerts": [
                {
                    "alert_id": a.alert_id,
                    "zone_id": a.zone_id,
                    "alert_type": getattr(a.alert_type, "value", a.alert_type),
                    "severity": a.severity.value,
                    "message": getattr(a, "_message", None),
                    "sensor_value": a.sensor_value,
                    "status": a.status.value,
                    "created_at": a.created_at.isoformat(),
                    "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
                    "resolution": a.resolution_note,
                    "bidon_count": len(self.bidon_repo.find_by_zone_and_status(a.zone_id, BidonStatus.IN_STOCK)),
                    "sheltered_in_z00": a.alert_id == evacuated
                }
                for a in alerts
            ]
        }
    
    def propose_target(self, alert_id: str) -> dict:
        """Best zone to receive the bidons of the zone in alert"""
        alert = get_active_alert(self.alert_repo, alert_id)
        count = len(self.bidon_repo.find_by_zone_and_status(alert.zone_id, BidonStatus.IN_STOCK))
        if not count:
            raise InvalidStatusError(f"La zone {alert.zone_id} ne contient aucun bidon à déplacer")
        
        in_alert = {a.zone_id for a in self.alert_repo.find_open_alerts()}
        candidates = [
            z for z in ZoneAllocator.sort_zones(self.zone_repo.get_all_zones())
            if z.zone_id not in in_alert and z.has_capacity_for(count)
        ]
        if not candidates:
            raise NoAvailableZoneError(
                f"Aucune zone sans alerte ne peut recevoir les {count} bidon(s) de {alert.zone_id}"
            )
        return {
            "alert_id": alert_id,
            "source_zone_id": alert.zone_id,
            "bidon_count": count,
            "proposed_zone": candidates[0].zone_id,
            "zones_available": [
                {"zone_id": z.zone_id, "available_capacity": z.available_capacity} for z in candidates
            ]
        }
    
    def close(self, alert_id: str, operator_id: str, note: str = None) -> dict:
        """Close an alert without moving anything"""
        get_active_alert(self.alert_repo, alert_id)
        if alert_id == self._evacuated_alert_id():
            raise InvalidStatusError("Ramenez d'abord les bidons de Z00 : l'alerte sera clôturée en même temps")
        self.alert_repo.resolve(alert_id, operator_id, (note or "").strip() or "Clôturée par l'opérateur")
        return {"success": True, "alert_id": alert_id, "message": "Alerte clôturée"}