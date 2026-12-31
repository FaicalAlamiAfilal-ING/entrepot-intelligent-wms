"""
Simulateur de capteurs

Une petite tâche de fond, dans l'application elle-même : toutes les N secondes
elle mesure (au hasard) les 6 zones et crée une alerte si une limite est dépassée.
"""

import logging
import threading

from src.application.use_cases.monitoring.detect_anomalies_use_case import DetectAnomaliesUseCase
from src.application.use_cases.monitoring.simulate_sensor_data_use_case import SimulateSensorDataUseCase
from src.infrastructure.persistence.repositories.alert_repository_impl import AlertRepositoryImpl
from src.infrastructure.persistence.repositories.sensor_reading_repository_impl import SensorReadingRepositoryImpl
from src.infrastructure.persistence.repositories.zone_repository_impl import ZoneRepositoryImpl
from src.infrastructure.persistence.sqlalchemy.database import SessionLocal
from src.shared.constants import ZONE_LAYOUT

logger = logging.getLogger(__name__)


def measure_all_zones(event_bus) -> int:
    """One reading per storage zone. Returns the number of new alerts."""
    db = SessionLocal()
    try:
        zone_repo, sensor_repo = ZoneRepositoryImpl(db), SensorReadingRepositoryImpl(db)
        simulate = SimulateSensorDataUseCase(zone_repo, event_bus, sensor_repo)
        detect = DetectAnomaliesUseCase(zone_repo, AlertRepositoryImpl(db), sensor_repo, event_bus)
        created = 0
        for zone_id in ZONE_LAYOUT:
            reading = simulate.execute(zone_id)
            result = detect.execute(
                zone_id, reading["temperature_c"], reading["humidity_percent"],
                reading["luminosity_lux"], already_stored=True
            )
            created += len(result["alerts_created"])
        return created
    finally:
        db.close()


class SensorSimulator:
    """Start / stop the background measurements"""
    
    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._stop = None
        self.interval = None
        self.cycles = 0
    
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()
    
    def start(self, event_bus, interval: int) -> bool:
        """False if it is already running"""
        with self._lock:
            if self.running:
                return False
            self.interval, self.cycles = interval, 0
            self._stop = threading.Event()
            self._thread = threading.Thread(
                target=self._run, args=(event_bus, interval, self._stop),
                name="sensor-simulator", daemon=True
            )
            self._thread.start()
            return True
    
    def stop(self) -> bool:
        """False if it is not running"""
        with self._lock:
            if not self.running:
                return False
            self._stop.set()
            self._thread.join(timeout=10)
            self._thread = None
            return True
    
    def _run(self, event_bus, interval: int, stop: threading.Event):
        while True:
            try:
                measure_all_zones(event_bus)
                self.cycles += 1
            except Exception:
                logger.exception("Simulateur de capteurs : mesure impossible")
            if stop.wait(interval):
                return


simulator = SensorSimulator()