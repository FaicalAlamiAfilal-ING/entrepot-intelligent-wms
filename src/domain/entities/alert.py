"""
Alert Entity - Represents sensor anomaly alerts

Business Logic:
- Sensors send data (temperature, humidity, luminosity)
- System checks thresholds
- If exceeded -> create ALERT
- Operator reviews + decides action
- Can relocate bidons to different zone
"""

from datetime import datetime
from typing import Optional

# BUG-01 FIX: Import AlertType, AlertSeverity, AlertStatus from the single
# source of truth in shared/constants.py (no more duplicate definitions).
from src.shared.constants import AlertType, AlertSeverity, AlertStatus


class Alert:
    """
    Represents sensor anomaly alert.

    Business Logic:
    - Sensors send data (temperature, humidity, light)
    - System checks thresholds
    - If exceeded -> create ALERT
    - Operator reviews + decides action
    - Can relocate bidons to different zone
    """

    def __init__(
        self,
        alert_id: str,
        alert_type: AlertType,
        zone_id: str,
        sensor_value: float,
        threshold_min: Optional[float] = None,
        threshold_max: Optional[float] = None,
        severity: AlertSeverity = AlertSeverity.MEDIUM
    ):
        self._alert_id = alert_id
        self._alert_type = alert_type
        self._zone_id = zone_id
        self._sensor_value = sensor_value
        self._threshold_min = threshold_min
        self._threshold_max = threshold_max
        self._severity = severity
        self._status = AlertStatus.OPEN
        self._created_at = datetime.now()
        self._resolved_at: Optional[datetime] = None
        self._resolution_note: Optional[str] = None

    # Properties
    @property
    def alert_id(self) -> str:
        return self._alert_id

    @property
    def alert_type(self) -> AlertType:
        return self._alert_type

    @property
    def zone_id(self) -> str:
        return self._zone_id

    @property
    def sensor_value(self) -> float:
        return self._sensor_value

    @property
    def threshold_min(self) -> Optional[float]:
        return self._threshold_min

    @property
    def threshold_max(self) -> Optional[float]:
        return self._threshold_max

    @property
    def severity(self) -> AlertSeverity:
        return self._severity

    @property
    def status(self) -> AlertStatus:
        return self._status

    @property
    def statut(self) -> AlertStatus:
        """Alias for status (used by some use cases)"""
        return self._status

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def resolved_at(self) -> Optional[datetime]:
        return self._resolved_at

    @property
    def resolution_note(self) -> Optional[str]:
        return self._resolution_note

    # Business methods
    def resolve(self, note: str) -> None:
        """Mark alert as resolved"""
        self._status = AlertStatus.RESOLVED
        self._resolved_at = datetime.now()
        self._resolution_note = note

    def acknowledge(self) -> None:
        """Mark alert as acknowledged (will monitor)"""
        self._status = AlertStatus.ACKNOWLEDGED
