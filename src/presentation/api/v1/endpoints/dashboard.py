"""
FastAPI Endpoints - Dashboard

GET /dashboard/summary - every figure of the dashboard in one call
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.application.use_cases.dashboard.get_dashboard_use_case import GetDashboardUseCase
from src.infrastructure.auth.permissions import get_current_user
from src.presentation.api.dependencies import (
    get_alert_repository, get_bidon_repository, get_commande_repository, get_db,
    get_sensor_reading_repository, get_temp_zone_state_repository, get_zone_repository,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(get_current_user)])


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)):
    """Stock, zones, FIFO, exits, damages, sensors and latest actions"""
    return GetDashboardUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_commande_repository(db),
        get_alert_repository(db), get_sensor_reading_repository(db), get_temp_zone_state_repository(db)
    ).execute()