"""
FastAPI Endpoints - Monitoring Workflow

Capteurs (simulés), alertes, relocalisation et zone temporaire Z00.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.application.use_cases.dashboard.get_dashboard_use_case import latest_readings
from src.application.use_cases.monitoring.confirm_relocation_use_case import ConfirmRelocationUseCase
from src.application.use_cases.monitoring.detect_anomalies_use_case import DetectAnomaliesUseCase
from src.application.use_cases.monitoring.extend_temp_zone_use_case import ExtendTempZoneUseCase
from src.application.use_cases.monitoring.get_temp_zone_status_use_case import GetTempZoneStatusUseCase
from src.application.use_cases.monitoring.manage_alerts_use_case import ManageAlertsUseCase
from src.application.use_cases.monitoring.resolve_temp_zone_use_case import ResolveTempZoneUseCase
from src.application.use_cases.monitoring.simulate_sensor_data_use_case import (
    SimulateSensorDataUseCase, reading_flags,
)
from src.application.use_cases.monitoring.trigger_lux_anomaly_use_case import TriggerLuxAnomalyUseCase
from src.infrastructure.auth.permissions import CurrentUser, get_current_user, require_warehouse
from src.infrastructure.sensor_simulator import simulator
from src.presentation.api.audit import audit_action
from src.presentation.api.dependencies import (
    get_alert_repository, get_bidon_repository, get_db, get_event_bus,
    get_sensor_reading_repository, get_temp_zone_state_repository, get_zone_repository,
)

router = APIRouter(
    prefix="/monitoring", tags=["monitoring"],
    dependencies=[Depends(get_current_user), Depends(audit_action)]
)


class SimulateSensorRequest(BaseModel):
    zone_id: str = Field(..., min_length=1, max_length=10)


class DetectAnomaliesRequest(BaseModel):
    zone_id: str = Field(..., min_length=1, max_length=10)
    temperature_c: float = Field(..., ge=-50, le=100)
    humidity_percent: float = Field(..., ge=0, le=100)
    luminosity_lux: float = Field(..., ge=0, le=100000)
    reading_id: Optional[str] = Field(None, description="Reading already stored by /simulate-sensor")


class ConfirmRelocationRequest(BaseModel):
    alert_id: str = Field(..., min_length=1, max_length=50)
    source_zone_id: str = Field(..., min_length=1, max_length=10)
    target_zone_id: str = Field(..., min_length=1, max_length=10)


class TriggerLuxRequest(BaseModel):
    zone_id: str = Field(..., min_length=1, max_length=10)
    luminosity_lux: float = Field(750.0, ge=0, le=100000)


class CloseAlertRequest(BaseModel):
    note: Optional[str] = Field(None, max_length=500)


class StartSimulatorRequest(BaseModel):
    interval: int = Field(30, ge=5, le=300, description="Seconds between two measurements")


def alerts_use_case(db: Session = Depends(get_db)) -> ManageAlertsUseCase:
    return ManageAlertsUseCase(
        get_alert_repository(db), get_zone_repository(db),
        get_bidon_repository(db), get_temp_zone_state_repository(db)
    )


# ---------------------------------------------------------------- capteurs

@router.post("/simulate-sensor")
def simulate_sensor(
    request_data: SimulateSensorRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """One simulated reading, stored in the history"""
    return SimulateSensorDataUseCase(
        get_zone_repository(db), event_bus, get_sensor_reading_repository(db)
    ).execute(request_data.zone_id)


@router.post("/detect-anomalies")
def detect_anomalies(
    request_data: DetectAnomaliesRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Compare a reading with the limits and open alerts if needed"""
    return DetectAnomaliesUseCase(
        get_zone_repository(db), get_alert_repository(db), get_sensor_reading_repository(db), event_bus
    ).execute(
        request_data.zone_id, request_data.temperature_c, request_data.humidity_percent,
        request_data.luminosity_lux, already_stored=request_data.reading_id is not None
    )


@router.get("/latest")
def latest(db: Session = Depends(get_db)):
    """Last reading of each zone"""
    return {"readings": latest_readings(get_sensor_reading_repository(db))}


@router.get("/history")
def sensor_history(
    zone_id: str = Query(..., min_length=1, max_length=10),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    """Readings of a zone, latest first"""
    rows = get_sensor_reading_repository(db).history_by_zone(zone_id=zone_id, limit=limit)
    return {
        "zone_id": zone_id,
        "count": len(rows),
        "readings": [
            {
                "sensor_id": m.sensor_id,
                "temperature_c": m.temperature_celsius,
                "humidity_percent": m.humidity_percent,
                "luminosity_lux": m.luminosity_lux,
                "timestamp": m.timestamp.isoformat() if m.timestamp else None,
                **reading_flags(m.temperature_celsius, m.humidity_percent, m.luminosity_lux)
            }
            for m in rows
        ],
    }


# ---------------------------------------------------------------- alertes

@router.get("/alerts")
def list_alerts(
    active_only: bool = Query(True),
    limit: int = Query(50, ge=1, le=500),
    use_case: ManageAlertsUseCase = Depends(alerts_use_case),
):
    """Alerts, most serious first (or the latest ones with active_only=false)"""
    return use_case.list(active_only, limit)


@router.get("/alerts/{alert_id}/propose-target")
def propose_target(alert_id: str, use_case: ManageAlertsUseCase = Depends(alerts_use_case)):
    """Best zone to move the bidons of the zone in alert"""
    return use_case.propose_target(alert_id)


@router.post("/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: str,
    request_data: CloseAlertRequest,
    use_case: ManageAlertsUseCase = Depends(alerts_use_case),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Close an alert without moving bidons (problem fixed on site)"""
    return use_case.close(alert_id, current_user.operator_id, request_data.note)


@router.post("/confirm-relocation")
def confirm_relocation(
    request_data: ConfirmRelocationRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Move the bidons of the zone in alert and close the alert"""
    return ConfirmRelocationUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_alert_repository(db), event_bus
    ).execute(
        request_data.alert_id, request_data.source_zone_id,
        request_data.target_zone_id, current_user.operator_id
    )


# ---------------------------------------------------------------- zone temporaire Z00

@router.post("/trigger-lux-anomaly")
def trigger_lux_anomaly(
    request_data: TriggerLuxRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Too much light in a zone: its bidons go to Z00 for 3 minutes"""
    return TriggerLuxAnomalyUseCase(
        get_zone_repository(db), get_alert_repository(db), get_temp_zone_state_repository(db),
        get_sensor_reading_repository(db), get_bidon_repository(db), event_bus
    ).execute(request_data.zone_id, request_data.luminosity_lux)


@router.get("/temp-zone/status")
def temp_zone_status(db: Session = Depends(get_db)):
    """State of Z00 and remaining time"""
    return GetTempZoneStatusUseCase(get_temp_zone_state_repository(db), get_bidon_repository(db)).execute()


@router.post("/temp-zone/extend")
def extend_temp_zone(
    db: Session = Depends(get_db), current_user: CurrentUser = Depends(require_warehouse)
):
    """One more minute (twice at most)"""
    return ExtendTempZoneUseCase(get_temp_zone_state_repository(db), get_bidon_repository(db)).execute()


@router.post("/temp-zone/resolve")
def resolve_temp_zone(
    db: Session = Depends(get_db), current_user: CurrentUser = Depends(require_warehouse)
):
    """Bring the bidons back to their zone and close the alert"""
    return ResolveTempZoneUseCase(
        get_temp_zone_state_repository(db), get_alert_repository(db),
        get_bidon_repository(db), get_zone_repository(db)
    ).execute(current_user.operator_id)


# ---------------------------------------------------------------- simulateur automatique

@router.post("/start-simulator")
def start_simulator(
    request_data: StartSimulatorRequest,
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Measure the 6 zones every N seconds, in the background"""
    started = simulator.start(event_bus, request_data.interval)
    return {
        "success": started,
        "running": True,
        "interval_seconds": simulator.interval,
        "message": f"Simulateur démarré : une mesure toutes les {simulator.interval} s" if started
        else "Le simulateur tourne déjà"
    }


@router.post("/stop-simulator")
def stop_simulator(current_user: CurrentUser = Depends(require_warehouse)):
    """Stop the background measurements"""
    stopped = simulator.stop()
    return {
        "success": stopped,
        "running": False,
        "message": "Simulateur arrêté" if stopped else "Le simulateur était déjà arrêté"
    }


@router.get("/simulator-status")
def get_simulator_status():
    return {"running": simulator.running, "interval_seconds": simulator.interval, "cycles": simulator.cycles}