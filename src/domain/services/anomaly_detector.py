"""
Business Rule: Sensor Threshold Detection

Check if sensor readings are within acceptable range.
"""

from typing import List
from src.domain.entities.alert import AlertType
from src.shared.constants import SENSOR_THRESHOLDS


class AnomalyDetector:
    """Detect sensor anomalies"""
    
    # Thresholds (centralized in src.shared.constants)
    TEMP_MIN = SENSOR_THRESHOLDS["temperature"]["min"]
    TEMP_MAX = SENSOR_THRESHOLDS["temperature"]["max"]
    HUMIDITY_MIN = SENSOR_THRESHOLDS["humidity"]["min"]
    HUMIDITY_MAX = SENSOR_THRESHOLDS["humidity"]["max"]
    LUMINOSITY_MIN = SENSOR_THRESHOLDS["luminosity"]["min"]
    LUMINOSITY_MAX = SENSOR_THRESHOLDS["luminosity"]["max"]
    
    @staticmethod
    def detect_anomalies(
        zone_id: str,
        temperature: float,
        humidity: float,
        luminosity: float
    ) -> List[dict]:
        """
        Check sensor values against thresholds.
        
        Thresholds:
        - Temperature: 18-23°C
        - Humidity: 45-55%
        - Luminosity: 300-700 lux
        
        Returns list of anomalies detected.
        """
        anomalies = []
        
        # Temperature check
        if temperature < AnomalyDetector.TEMP_MIN:
            anomalies.append({
                "type": AlertType.TEMPERATURE_TOO_LOW,
                "value": temperature,
                "threshold": AnomalyDetector.TEMP_MIN,
                "severity": AnomalyDetector._calculate_severity(
                    temperature,
                    AnomalyDetector.TEMP_MIN,
                    AnomalyDetector.TEMP_MAX
                )
            })
        elif temperature > AnomalyDetector.TEMP_MAX:
            anomalies.append({
                "type": AlertType.TEMPERATURE_TOO_HIGH,
                "value": temperature,
                "threshold": AnomalyDetector.TEMP_MAX,
                "severity": AnomalyDetector._calculate_severity(
                    temperature,
                    AnomalyDetector.TEMP_MIN,
                    AnomalyDetector.TEMP_MAX
                )
            })
        
        # Humidity check
        if humidity < AnomalyDetector.HUMIDITY_MIN:
            anomalies.append({
                "type": AlertType.HUMIDITY_TOO_LOW,
                "value": humidity,
                "threshold": AnomalyDetector.HUMIDITY_MIN,
                "severity": AnomalyDetector._calculate_severity(
                    humidity,
                    AnomalyDetector.HUMIDITY_MIN,
                    AnomalyDetector.HUMIDITY_MAX
                )
            })
        elif humidity > AnomalyDetector.HUMIDITY_MAX:
            anomalies.append({
                "type": AlertType.HUMIDITY_TOO_HIGH,
                "value": humidity,
                "threshold": AnomalyDetector.HUMIDITY_MAX,
                "severity": AnomalyDetector._calculate_severity(
                    humidity,
                    AnomalyDetector.HUMIDITY_MIN,
                    AnomalyDetector.HUMIDITY_MAX
                )
            })
        
        # Luminosity check
        if luminosity < AnomalyDetector.LUMINOSITY_MIN:
            anomalies.append({
                "type": AlertType.LUMINOSITY_TOO_LOW,
                "value": luminosity,
                "threshold": AnomalyDetector.LUMINOSITY_MIN,
                "severity": AnomalyDetector._calculate_severity(
                    luminosity,
                    AnomalyDetector.LUMINOSITY_MIN,
                    AnomalyDetector.LUMINOSITY_MAX
                )
            })
        elif luminosity > AnomalyDetector.LUMINOSITY_MAX:
            anomalies.append({
                "type": AlertType.LUMINOSITY_TOO_HIGH,
                "value": luminosity,
                "threshold": AnomalyDetector.LUMINOSITY_MAX,
                "severity": AnomalyDetector._calculate_severity(
                    luminosity,
                    AnomalyDetector.LUMINOSITY_MIN,
                    AnomalyDetector.LUMINOSITY_MAX
                )
            })
        
        return anomalies
    
    @staticmethod
    def _calculate_severity(value: float, min_val: float, max_val: float) -> str:
        """Calculate severity based on how far out of range"""
        if min_val <= value <= max_val:
            return "LOW"
        
        # How far out of range? (as percentage)
        if value < min_val:
            deviation = (min_val - value) / min_val * 100
        else:
            deviation = (value - max_val) / max_val * 100
        
        if deviation > 20:
            return "CRITICAL"
        elif deviation > 10:
            return "HIGH"
        else:
            return "MEDIUM"
