"""
Use Case: Detect Anomalies

Monitoring Workflow - Phase 2

Flow:
1. Get sensor reading
2. Call AnomalyDetector service to check thresholds
3. If breached, create an Alert (or refresh the one already open for the same problem)
4. Publish event
"""

from uuid import uuid4

from src.domain.entities.alert import Alert
from src.domain.events.all_events import AnomalyDetectedEvent
from src.domain.services.anomaly_detector import AnomalyDetector
from src.shared.constants import AlertSeverity, SENSOR_THRESHOLDS
from src.shared.exceptions import InvalidStatusError, ZoneNotFoundError

LABELS = {"temperature": "Température", "humidity": "Humidité", "luminosity": "Luminosité"}


def describe_anomaly(alert_type: str, value: float) -> str:
    """Example: 'Température 26,5 °C au-dessus du maximum 23 °C'"""
    sensor = alert_type.split("_")[0]
    limits = SENSOR_THRESHOLDS[sensor]
    if alert_type.endswith("_low"):
        side = f"en dessous du minimum {limits['min']:g}"
    else:
        side = f"au-dessus du maximum {limits['max']:g}"
    return f"{LABELS[sensor]} {value:g} {limits['unit']} {side} {limits['unit']}".replace(".", ",")


class DetectAnomaliesUseCase:
    """Detect sensor anomalies and create alerts"""
    
    def __init__(self, zone_repo, alert_repo, sensor_repo, event_bus):
        self.zone_repo = zone_repo
        self.alert_repo = alert_repo
        self.sensor_repo = sensor_repo
        self.event_bus = event_bus
    
    def execute(
        self,
        zone_id: str,
        temperature_c: float,
        humidity_percent: float,
        luminosity_lux: float,
        already_stored: bool = False
    ) -> dict:
        """
        Check sensor readings for anomalies
        
        Args:
            already_stored: True if this reading is already in the history
        """
        zone = self.zone_repo.get_by_id(zone_id)
        if not zone:
            raise ZoneNotFoundError(f"Zone {zone_id} introuvable")
        if not zone.is_storage_zone:
            raise InvalidStatusError(f"La zone {zone_id} n'a pas de capteurs")
        
        if not already_stored:
            self.sensor_repo.save_reading(zone_id, temperature_c, humidity_percent, luminosity_lux)
        
        anomalies = AnomalyDetector.detect_anomalies(
            zone_id=zone_id,
            temperature=temperature_c,
            humidity=humidity_percent,
            luminosity=luminosity_lux
        )
        
        created, updated, details = [], [], []
        for anomaly in anomalies:
            alert_type = anomaly["type"].value
            message = describe_anomaly(alert_type, anomaly["value"])
            severity = AlertSeverity(anomaly["severity"].lower())
            alert = self.alert_repo.find_open_for(zone_id, alert_type)
            is_new = alert is None
            if is_new:
                too_low = alert_type.endswith("_low")
                alert = Alert(
                    alert_id=f"ALERT-{uuid4().hex[:8].upper()}",
                    alert_type=anomaly["type"],
                    zone_id=zone_id,
                    sensor_value=anomaly["value"],
                    threshold_min=anomaly["threshold"] if too_low else None,
                    threshold_max=None if too_low else anomaly["threshold"],
                    severity=severity
                )
            alert._sensor_value = anomaly["value"]
            alert._severity = severity
            alert._message = message
            self.alert_repo.save(alert)
            (created if is_new else updated).append(alert.alert_id)
            details.append({
                "alert_id": alert.alert_id,
                "type": alert_type,
                "value": anomaly["value"],
                "threshold": anomaly["threshold"],
                "severity": anomaly["severity"],
                "message": message
            })
            if is_new:
                self.event_bus.publish(AnomalyDetectedEvent(
                    alert_id=alert.alert_id, zone_id=zone_id, anomaly_type=alert_type,
                    sensor_value=anomaly["value"], severity=anomaly["severity"]
                ))
        
        return {
            "zone_id": zone_id,
            "anomalies_detected": bool(anomalies),
            "anomaly_count": len(anomalies),
            "anomalies": details,
            "alerts_created": created,
            "alerts_updated": updated,
            "temperature_c": temperature_c,
            "humidity_percent": humidity_percent,
            "luminosity_lux": luminosity_lux
        }