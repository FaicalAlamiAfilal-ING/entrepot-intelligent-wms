"""
Use Case: Simulate Sensor Data

Monitoring Workflow - Phase 1

Flow:
1. Generate a sensor reading (temperature, humidity, luminosity)
2. Store it in the history
3. Publish event

Aucun vrai capteur n'est branché : les valeurs sont tirées au hasard autour de
valeurs normales, avec de temps en temps une dérive volontaire.
"""

import random
from datetime import datetime

from src.domain.events.all_events import SensorDataSimulatedEvent
from src.domain.value_objects.sensor_reading import SensorReading
from src.shared.constants import SENSOR_THRESHOLDS
from src.shared.exceptions import InvalidStatusError, ZoneNotFoundError


def reading_flags(temperature: float, humidity: float, luminosity: float) -> dict:
    """Is each value inside its limits?"""
    def ok(name, value):
        limits = SENSOR_THRESHOLDS[name]
        return limits["min"] <= value <= limits["max"]
    
    return {
        "temperature_ok": ok("temperature", temperature),
        "humidity_ok": ok("humidity", humidity),
        "luminosity_ok": ok("luminosity", luminosity),
    }


class SimulateSensorDataUseCase:
    """Simulate sensor readings for monitoring"""
    
    # All zones share the same baseline: base value, normal variation
    BASELINE = {
        "temperature": (20.5, 2.0),
        "humidity": (50.0, 4.0),
        "luminosity": (500.0, 150.0),
    }
    # Abnormal ranges used when a drift is simulated
    DRIFTS = {
        "temperature": [(14.5, 17.5), (23.6, 27.5)],
        "humidity": [(38.0, 44.0), (56.0, 66.0)],
        "luminosity": [(150.0, 280.0), (720.0, 900.0)],
    }
    ANOMALY_RATE = 0.06  # about 1 reading out of 16
    
    def __init__(self, zone_repo, event_bus, sensor_repo=None):
        self.zone_repo = zone_repo
        self.event_bus = event_bus
        self.sensor_repo = sensor_repo
    
    def _draw(self) -> dict:
        values = {name: random.uniform(base - var, base + var) for name, (base, var) in self.BASELINE.items()}
        if random.random() < self.ANOMALY_RATE:
            name = random.choice(list(self.DRIFTS))
            values[name] = random.uniform(*random.choice(self.DRIFTS[name]))
        return values
    
    def execute(self, zone_id: str) -> dict:
        """Generate and store one simulated reading for a zone"""
        zone = self.zone_repo.get_by_id(zone_id)
        if not zone:
            raise ZoneNotFoundError(f"Zone {zone_id} introuvable")
        if not zone.is_storage_zone:
            raise InvalidStatusError(f"La zone {zone_id} n'a pas de capteurs")
        
        values = self._draw()
        reading = SensorReading(
            temperature=round(values["temperature"], 1),
            humidity=round(values["humidity"], 1),
            luminosity=round(values["luminosity"])
        )
        now = datetime.now()
        reading_id = self.sensor_repo.save_reading(
            zone_id, reading.temperature, reading.humidity, reading.luminosity, now
        ) if self.sensor_repo else None
        
        self.event_bus.publish(SensorDataSimulatedEvent(
            zone_id=zone_id, temperature=reading.temperature, humidity=reading.humidity,
            luminosity=reading.luminosity, timestamp=now
        ))
        
        return {
            "reading_id": reading_id,
            "zone_id": zone_id,
            "temperature_c": reading.temperature,
            "humidity_percent": reading.humidity,
            "luminosity_lux": reading.luminosity,
            **reading_flags(reading.temperature, reading.humidity, reading.luminosity),
            "timestamp": now.isoformat()
        }