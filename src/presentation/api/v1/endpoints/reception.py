"""
FastAPI Endpoints - Reception Workflow

Routes:
POST /reception/create-bc - Create purchase order
POST /reception/generate-bl-excel - Generate BL template
POST /reception/upload-bl - Upload delivery note
POST /reception/validate-bl - Validate BL against BC
POST /reception/generate-bidons - Finalize bidons
POST /reception/send-bc-to-supplier - Simulated supplier: creates the delivery
GET  /reception/bc-list - Orders still waiting for their delivery
GET  /reception/download-bl/{filename} - Excel delivery note
"""

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session
from pathlib import Path

from src.presentation.api.dependencies import (
    get_db,
    get_event_bus,
    get_commande_repository,
    get_bidon_repository,
)
from src.application.use_cases.reception.create_bc_use_case import CreateBCUseCase
from src.application.use_cases.reception.generate_bl_excel_use_case import GenerateBLExcelUseCase
from src.application.use_cases.reception.upload_bl_use_case import UploadBLUseCase
from src.application.use_cases.reception.validate_bl_use_case import ValidateBLUseCase
from src.application.use_cases.reception.generate_bidons_use_case import GenerateBidonsUseCase
from src.application.use_cases.reception.send_bc_to_supplier_use_case import SendBCToSupplierUseCase
from src.shared.exceptions import NotFoundError, ValidationError
from src.infrastructure.reference_generator import ReferenceGenerator
from src.shared.constants import CommandeStatus
from src.infrastructure.bl_file_generator import BLFileGenerator
from src.infrastructure.auth.permissions import get_current_user, require_purchasing
from src.infrastructure.persistence.sqlalchemy.models import BordereauLivraisonModel
from src.presentation.api.audit import audit_action

router = APIRouter(
    prefix="/reception", tags=["reception"],
    dependencies=[Depends(get_current_user), Depends(audit_action)]
)


class BidonUploadItem(BaseModel):
    """A single bidon entry in a BL upload or validation payload."""
    bidon_id: Optional[str] = Field(None, max_length=50)
    poids_declare_kg: Optional[float] = Field(None, gt=0, le=1000)
    bl_id: Optional[str] = Field(None, max_length=50)
    
    @field_validator('poids_declare_kg')
    @classmethod
    def validate_weight(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Le poids doit être positif')
        return v


class CreateBCRequest(BaseModel):
    """Request model for creating BC"""
    quantity_kg: float = Field(..., gt=0, le=100000, description="Quantity in kg")
    date_souhaitee: str = Field(..., description="Expected date (ISO format)")
    
    @field_validator('date_souhaitee')
    @classmethod
    def validate_date(cls, v):
        if not v or not v.strip():
            raise ValueError('La date souhaitée est obligatoire')
        return v.strip()


class UploadBLRequest(BaseModel):
    """Request model for uploading BL"""
    commande_id: str = Field(..., min_length=1, max_length=50)
    bl_date: str = Field(..., description="BL date (ISO format)")
    bidons_data: List[BidonUploadItem] = Field(default_factory=list, description="List of bidons")
    
    @field_validator('commande_id')
    @classmethod
    def validate_commande_id(cls, v):
        if not v or not v.strip():
            raise ValueError('La commande est obligatoire')
        return v.strip()


class ValidateBLRequest(BaseModel):
    """Request model for validating BL"""
    commande_id: str = Field(..., min_length=1, max_length=50)
    bl_date: str = Field(..., description="BL date (ISO format)")
    bidons_data: List[BidonUploadItem] = Field(default_factory=list, description="List of bidons")
    
    @field_validator('commande_id')
    @classmethod
    def validate_commande_id(cls, v):
        if not v or not v.strip():
            raise ValueError('La commande est obligatoire')
        return v.strip()


class SendBCRequest(BaseModel):
    """Request model for sending BC to supplier"""
    commande_id: str = Field(..., min_length=1, max_length=50)
    
    @field_validator('commande_id')
    @classmethod
    def validate_commande_id(cls, v):
        if not v or not v.strip():
            raise ValueError('La commande est obligatoire')
        return v.strip()


class CommandeRequest(BaseModel):
    """Request model for an action on one order"""
    commande_id: str = Field(..., min_length=1, max_length=50)


def parse_date(value: str) -> datetime:
    """ISO date -> datetime, or a clear message"""
    try:
        return datetime.fromisoformat(value.strip()).replace(tzinfo=None)
    except ValueError:
        raise ValidationError(f"Date invalide : {value} (format attendu : AAAA-MM-JJ)")


@router.post("/create-bc", dependencies=[Depends(require_purchasing)])
def create_bc(
    request_data: CreateBCRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
):
    """Create purchase order. The number of 30 kg bidons is rounded up."""
    desired_date = parse_date(request_data.date_souhaitee)
    bc_reference = ReferenceGenerator.generate_bc_reference(db, desired_date)
    return CreateBCUseCase(get_commande_repository(db), event_bus).execute(
        bc_reference, request_data.quantity_kg, desired_date
    )


@router.post("/send-bc-to-supplier", dependencies=[Depends(require_purchasing)])
def send_bc_to_supplier(
    request_data: SendBCRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
):
    """
    Send BC to supplier (simulated):
    1. Generate Bidon IDs (BID-YYYY-MM-XXXX) and BL ID (BL-YYYY-XXXX)
    2. Simulate delivery date (mostly on time, sometimes early or late)
    3. Create the Excel delivery note in Generated_BLs/
    4. Return the comparison between order and delivery
    """
    return SendBCToSupplierUseCase(
        get_commande_repository(db), get_bidon_repository(db), db, event_bus
    ).execute(request_data.commande_id)


@router.post("/generate-bl-excel", dependencies=[Depends(require_purchasing)])
def generate_bl_excel(
    request_data: CommandeRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
):
    """Empty delivery note to be filled by a supplier"""
    result = GenerateBLExcelUseCase(get_commande_repository(db), event_bus).execute(request_data.commande_id)
    return {**result, "download_url": f"/api/v1/reception/download-bl/{result['filename']}"}


@router.post("/upload-bl", dependencies=[Depends(require_purchasing)])
def upload_bl(
    request_data: UploadBLRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
):
    """Enter a delivery note by hand and create its bidons"""
    date = parse_date(request_data.bl_date)
    generated_ids = iter(ReferenceGenerator.generate_bidon_ids(db, len(request_data.bidons_data), date))
    bidons = []
    for item in request_data.bidons_data:
        new_id = next(generated_ids)
        bidons.append({**item.model_dump(), "bidon_id": item.bidon_id or new_id})
    ids = [b["bidon_id"] for b in bidons]
    if len(set(ids)) != len(ids) or get_bidon_repository(db).find_by_ids(ids):
        raise ValidationError("Un numéro de bidon est en double ou existe déjà")
    
    def save_delivery_note(bl_reference, commande_id, delivery_date, created):
        db.add(BordereauLivraisonModel(
            bl_id=bl_reference, commande_id=commande_id, nb_bidons=len(created),
            total_kg=sum(b["poids_declare_kg"] or 30.0 for b in bidons),
            date_livraison=delivery_date, date_reception=datetime.now()
        ))
        db.commit()
    
    use_case = UploadBLUseCase(
        get_bidon_repository(db), get_commande_repository(db), event_bus, save_delivery_note
    )
    return use_case.execute(
        request_data.commande_id, ReferenceGenerator.generate_bl_reference(db, date), date, bidons
    )


@router.post("/validate-bl", dependencies=[Depends(require_purchasing)])
def validate_bl(
    request_data: ValidateBLRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
):
    """
    Check a delivery note before entering it (nothing is saved):
    delivery date, number of bidons, color-coded status and warnings
    """
    use_case = ValidateBLUseCase(get_bidon_repository(db), get_commande_repository(db), event_bus)
    return use_case.validate_payload(
        request_data.commande_id, parse_date(request_data.bl_date), request_data.bidons_data
    )


@router.post("/generate-bidons", dependencies=[Depends(require_purchasing)])
def generate_bidons(
    request_data: CommandeRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
):
    """Finalize bidons and mark ready for weighing"""
    return GenerateBidonsUseCase(
        get_bidon_repository(db), get_commande_repository(db), event_bus
    ).execute(request_data.commande_id)


@router.get("/download-bl/{filename}")
def download_bl(filename: str):
    """Download BL Excel file from Generated_BLs folder"""
    folder = Path(BLFileGenerator.get_folder_path()).resolve()
    target = (folder / filename).resolve()
    if target.parent != folder or not target.is_file():
        raise NotFoundError(f"Fichier {filename} introuvable")
    return FileResponse(
        path=target,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@router.get("/bc-list")
def get_bc_list(db: Session = Depends(get_db)):
    """Orders whose delivery has not been received yet"""
    commandes = get_commande_repository(db).find_by_statuses([CommandeStatus.PENDING_WEIGHING])
    return [
        {
            "commande_id": cmd.commande_id,
            "bc_reference": cmd.bc_reference,
            "quantity_expected_kg": cmd.quantity_expected_kg,
            "quantity_expected_bidons": cmd.quantity_expected_bidons,
            "date_souhaitee": cmd.date_souhaitee.isoformat() if cmd.date_souhaitee else None,
            "status": cmd.statut.value,
        }
        for cmd in commandes if not cmd.bl_reference
    ]