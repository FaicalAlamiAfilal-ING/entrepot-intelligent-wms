"""
FastAPI Endpoints - Placement Workflow

Routes:
GET /placement/unplaced-by-bl - Get unplaced bidons grouped by BL (oldest first)
GET /placement/z07-non-conformes - Get non-conformes in Z07 grouped by BL
GET /placement/warehouse-status - Get warehouse map data (all zones capacity/weight/count)
POST /placement/propose-zone - Propose zone
POST /placement/confirm-placement - Operator confirms zone
POST /placement/update-occupancy - Update zone occupancy
POST /placement/propose-zone-by-bl, /placement/confirm-placement-by-bl - Same for a whole delivery
POST /placement/initiate-return-procedure - Move non-conformes to the red zone Z07
POST /placement/return-to-supplier - Send the bidons of Z07 back
GET  /placement/returns, /placement/qr-preview, /placement/download-qr-codes
"""

from collections import Counter

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from typing import Optional
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.presentation.api.dependencies import (
    get_db,
    get_event_bus,
    get_bidon_repository,
    get_zone_repository,
    get_proposal_repository,
    get_commande_repository,
    get_alert_repository,
)
from src.application.use_cases.placement.propose_zone_use_case import ProposeZoneUseCase
from src.application.use_cases.placement.confirm_placement_use_case import ConfirmPlacementUseCase
from src.application.use_cases.placement.update_zone_occupancy_use_case import UpdateZoneOccupancyUseCase
from src.application.use_cases.placement.get_unplaced_bidons_by_bl_use_case import GetUnplacedBidonsByBLUseCase
from src.application.use_cases.placement.get_placed_bidons_by_bl_use_case import GetPlacedBidonsByBLUseCase
from src.application.use_cases.placement.get_warehouse_status_use_case import GetWarehouseStatusUseCase
from src.application.use_cases.placement.move_non_conformes_to_z07_use_case import MoveNonConformesToZ07UseCase
from src.application.use_cases.placement.propose_zone_by_bl_use_case import ProposeZoneByBLUseCase
from src.application.use_cases.placement.confirm_placement_by_bl_use_case import ConfirmPlacementByBLUseCase
from src.application.use_cases.placement.get_z07_non_conformes_use_case import GetZ07NonConformesUseCase
from src.application.use_cases.placement.download_qr_codes_use_case import DownloadQRCodesUseCase
from src.application.use_cases.placement.generate_placement_qr_code_use_case import GeneratePlacementQRCodeUseCase
from src.application.use_cases.placement.initiate_return_procedure_use_case import InitiateReturnProcedureUseCase
from src.infrastructure.auth.permissions import CurrentUser, get_current_user, require_warehouse
from src.infrastructure.persistence.repositories.return_repository_impl import ReturnRepositoryImpl
from src.presentation.api.audit import audit_action
from src.shared.constants import BidonStatus
from src.shared.exceptions import ValidationError

router = APIRouter(
    prefix="/placement", tags=["placement"],
    dependencies=[Depends(get_current_user), Depends(audit_action)]
)


class ProposeZoneRequest(BaseModel):
    commande_id: Optional[str] = Field(None, max_length=50)
    bl_id: Optional[str] = Field(None, max_length=50)


class ConfirmPlacementRequest(BaseModel):
    proposal_id: str = Field(..., min_length=1, max_length=50)
    zone_id: Optional[str] = Field(None, max_length=10)
    operator_override: bool = Field(False)


class UpdateOccupancyRequest(BaseModel):
    zone_id: str = Field(..., min_length=1, max_length=10)


class ReturnToSupplierRequest(BaseModel):
    bl_id: Optional[str] = Field(None, max_length=50, description="Only this delivery")
    reason: Optional[str] = Field(None, max_length=500)


class ProposeZoneByBLRequest(BaseModel):
    bl_id: str = Field(..., min_length=1, max_length=50)


class ConfirmPlacementByBLRequest(BaseModel):
    bl_id: str = Field(..., min_length=1, max_length=50)
    zone_id: Optional[str] = Field(None, max_length=10, description="Empty = best zone(s)")
    proposal_id: Optional[str] = Field(None, max_length=50)
    allow_split: bool = Field(False, description="Use other zones if this one is too small")


def with_alerts(proposal: dict, db: Session) -> dict:
    """Tell the operator which zones have an open alert"""
    alerts = Counter(a.zone_id for a in get_alert_repository(db).find_open_alerts())
    for zone in proposal["zones_available"]:
        zone["open_alerts"] = alerts[zone["zone_id"]]
    return proposal


@router.get("/unplaced-by-bl")
def get_unplaced_by_bl(db: Session = Depends(get_db)):
    """Accepted bidons waiting for a place"""
    return GetUnplacedBidonsByBLUseCase(get_bidon_repository(db), get_commande_repository(db)).execute()


@router.get("/placed-by-bl")
def get_placed_by_bl(db: Session = Depends(get_db)):
    """Stored bidons"""
    return GetPlacedBidonsByBLUseCase(get_bidon_repository(db)).execute()


@router.get("/z07-non-conformes")
def get_z07_non_conformes(db: Session = Depends(get_db)):
    """Refused bidons waiting in the red zone"""
    bidon_repo = get_bidon_repository(db)
    return {
        **GetZ07NonConformesUseCase(bidon_repo).execute(),
        "waiting_move": bidon_repo.count_by_status(BidonStatus.NON_CONFORMING)
    }


@router.get("/warehouse-status")
def get_warehouse_status(db: Session = Depends(get_db)):
    """Occupancy of every zone"""
    return GetWarehouseStatusUseCase(get_bidon_repository(db), get_zone_repository(db)).execute()


@router.get("/returns")
def get_returns(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)):
    """Returns to the supplier, latest first"""
    return {
        "items": [
            {
                "procedure_id": r.procedure_id,
                "bidon_ids": r.bidon_ids.split(","),
                "operator_id": r.operator_id,
                "reason": r.reason_summary,
                "status": r.status,
                "date": r.date_completed.isoformat() if r.date_completed else None
            }
            for r in ReturnRepositoryImpl(db).list_returns(limit)
        ]
    }


@router.post("/propose-zone")
def propose_zone(
    request_data: ProposeZoneRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Best zone(s) for an order (or a delivery)"""
    if request_data.commande_id:
        result = ProposeZoneUseCase(
            get_bidon_repository(db), get_zone_repository(db), get_proposal_repository(db),
            get_commande_repository(db), event_bus
        ).execute(request_data.commande_id)
    elif request_data.bl_id:
        result = ProposeZoneByBLUseCase(
            get_bidon_repository(db), get_zone_repository(db), get_proposal_repository(db), event_bus
        ).execute(request_data.bl_id)
    else:
        raise ValidationError("Indiquez une commande ou un bon de livraison")
    return with_alerts(result, db)


@router.post("/confirm-placement")
def confirm_placement(
    request_data: ConfirmPlacementRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Confirm a proposal"""
    use_case = ConfirmPlacementUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_proposal_repository(db),
        get_commande_repository(db), event_bus
    )
    return use_case.execute(
        request_data.proposal_id, request_data.zone_id,
        request_data.operator_override, current_user.operator_id
    )


@router.post("/update-occupancy")
def update_occupancy(
    request_data: UpdateOccupancyRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Recount the bidons of a zone"""
    return UpdateZoneOccupancyUseCase(
        get_bidon_repository(db), get_zone_repository(db), event_bus
    ).execute(request_data.zone_id)


@router.get("/download-qr-codes")
def download_qr_codes(
    bl_id: str = Query(..., min_length=1, max_length=50), db: Session = Depends(get_db)
):
    """ZIP file with the QR codes of a delivery"""
    result = DownloadQRCodesUseCase(get_bidon_repository(db)).execute(bl_id)
    return Response(
        content=result["zip_data"], media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{result["filename"]}"'}
    )


@router.get("/qr-preview")
def qr_preview(
    bidon_id: str = Query(..., min_length=1, max_length=50), db: Session = Depends(get_db)
):
    """QR code image of one bidon"""
    return GeneratePlacementQRCodeUseCase(get_bidon_repository(db)).execute(bidon_id)


@router.post("/initiate-return-procedure")
def initiate_return_procedure(
    db: Session = Depends(get_db), current_user: CurrentUser = Depends(require_warehouse)
):
    """Step 1 of a return: refused bidons go to the red zone Z07"""
    return MoveNonConformesToZ07UseCase(
        get_bidon_repository(db), get_zone_repository(db), get_commande_repository(db),
        ReturnRepositoryImpl(db), current_user.operator_id
    ).execute()


@router.post("/return-to-supplier")
def return_to_supplier(
    request_data: ReturnToSupplierRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Step 2 of a return: the bidons leave Z07 and go back to the supplier"""
    return InitiateReturnProcedureUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_commande_repository(db),
        ReturnRepositoryImpl(db)
    ).execute(current_user.operator_id, request_data.bl_id, request_data.reason)


@router.post("/propose-zone-by-bl")
def propose_zone_by_bl(
    request_data: ProposeZoneByBLRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Best zone(s) for all the bidons of a delivery"""
    return with_alerts(ProposeZoneByBLUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_proposal_repository(db), event_bus
    ).execute(request_data.bl_id), db)


@router.post("/confirm-placement-by-bl")
def confirm_placement_by_bl(
    request_data: ConfirmPlacementByBLRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Store all the bidons of a delivery and create their QR codes"""
    use_case = ConfirmPlacementByBLUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_commande_repository(db),
        get_proposal_repository(db), current_user.operator_id, event_bus
    )
    return use_case.execute(
        request_data.bl_id, request_data.zone_id, request_data.proposal_id, request_data.allow_split
    )