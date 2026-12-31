"""
FastAPI Endpoints - Weighing Workflow

Routes:
POST /weighing/simulate-weight - Record weight
POST /weighing/propose-conformity - Propose conformity status
POST /weighing/confirm-weighing - Operator confirms decision
POST /weighing/operator-confirm-results - Operator confirms with overrides
POST /weighing/override - Manual decision on one bidon
GET  /weighing/pending, /weighing/history
"""

from fastapi import APIRouter, Depends, Query
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from src.presentation.api.dependencies import (
    get_db,
    get_event_bus,
    get_bidon_repository,
    get_proposal_repository,
    get_commande_repository,
)
from src.application.use_cases.weighing.simulate_weight_use_case import SimulateWeightUseCase
from src.application.use_cases.weighing.propose_conformity_use_case import ProposeConformityUseCase
from src.application.use_cases.weighing.confirm_weighing_use_case import ConfirmWeighingUseCase
from src.application.use_cases.weighing.operator_confirm_results_use_case import OperatorConfirmResultsUseCase
from src.application.services.commande_progress import refresh_commande
from src.presentation.api.audit import audit_action
from src.shared.constants import BidonStatus
from src.shared.exceptions import BidonNotFoundError
from src.infrastructure.auth.permissions import CurrentUser, get_current_user, require_warehouse


# Pydantic models with validation
class SimulateWeightRequest(BaseModel):
    """Request model for simulate weight with validation"""
    bidon_id: str = Field(..., min_length=1, max_length=50, description="Bidon ID")
    weight_kg: float = Field(..., gt=0, le=1000, description="Weight in kg (must be positive, max 1000kg)")
    
    @field_validator('bidon_id')
    @classmethod
    def validate_bidon_id(cls, v):
        if not v or not v.strip():
            raise ValueError('Le bidon est obligatoire')
        return v.strip()


class ProposeConformityRequest(BaseModel):
    """Request model for propose conformity with validation"""
    bidon_id: str = Field(..., min_length=1, max_length=50, description="Bidon ID")
    
    @field_validator('bidon_id')
    @classmethod
    def validate_bidon_id(cls, v):
        if not v or not v.strip():
            raise ValueError('Le bidon est obligatoire')
        return v.strip()


class ConfirmWeighingRequest(BaseModel):
    """Request model for confirm weighing with validation"""
    proposal_id: str = Field(..., min_length=1, max_length=50, description="Proposal ID")
    operator_choice: str = Field(..., pattern="^[ABC]$", description="Operator choice: A, B, or C")
    override_comment: Optional[str] = Field(None, max_length=500, description="Override reason")
    
    @field_validator('proposal_id')
    @classmethod
    def validate_proposal_id(cls, v):
        if not v or not v.strip():
            raise ValueError('La proposition est obligatoire')
        return v.strip()


class OverrideItem(BaseModel):
    """Override item with validation"""
    bidon_id: str = Field(..., min_length=1, max_length=50)
    status: str = Field(..., pattern="^(conforming|non_conforming)$")
    reason: str = Field(..., min_length=20, max_length=500)

    @field_validator('bidon_id')
    @classmethod
    def validate_bidon_id(cls, v):
        if not v or not v.strip():
            raise ValueError('Le bidon est obligatoire')
        return v.strip()
    
    @field_validator('reason')
    @classmethod
    def validate_reason(cls, v):
        if not v or not v.strip():
            raise ValueError('La raison est obligatoire')
        return v.strip()


class ConfirmResultsRequest(BaseModel):
    """Request model for operator confirm results with validation"""
    overrides: Optional[List[OverrideItem]] = Field(None, description="Optional overrides")


router = APIRouter(
    prefix="/weighing", tags=["weighing"],
    dependencies=[Depends(get_current_user), Depends(audit_action)]
)


@router.get("/pending")
def get_pending_weighing(db: Session = Depends(get_db)):
    """Get bidons pending weighing"""
    bidons = get_bidon_repository(db).find_by_status(BidonStatus.PENDING_WEIGHING)
    return [
        {
            "bidon_id": b.bidon_id,
            "cmd_id": b.cmd_id,
            "bc_id": b.bc_id,
            "bl_id": b.bl_id,
            "poids_declare_kg": b.poids_declare_kg,
            "status": b.statut.value,
        }
        for b in sorted(bidons, key=lambda b: b.bidon_id)
    ]


@router.get("/history")
def get_weighing_history(db: Session = Depends(get_db)):
    """All bidons that have been weighed, latest first"""
    weighed = [b for b in get_bidon_repository(db).find_all() if b.is_weighed]
    weighed.sort(key=lambda b: (b.date_pesee.isoformat() if b.date_pesee else "", b.bidon_id), reverse=True)
    return [
        {
            "bidon_id": b.bidon_id,
            "bl_id": b.bl_id,
            "cmd_id": b.cmd_id,
            "bc_id": b.bc_id,
            "poids_declare_kg": b.poids_declare_kg,
            "poids_reel_kg": b.poids_reel_kg,
            "offset_kg": b.offset_kg,
            "is_conforme": b.is_conforme,
            "statut": b.statut.value,
            "conformity_source": b.conformity_source,
            "conformity_reason": b.conformity_reason,
            "date_pesee": b.date_pesee.isoformat() if b.date_pesee else None,
        }
        for b in weighed
    ]


@router.post("/simulate-weight")
def simulate_weight(
    request_data: SimulateWeightRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Record weight from scale"""
    return SimulateWeightUseCase(
        get_bidon_repository(db), event_bus, get_commande_repository(db)
    ).execute(request_data.bidon_id, request_data.weight_kg)


@router.post("/propose-conformity")
def propose_conformity(
    request_data: ProposeConformityRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Propose conformity status"""
    return ProposeConformityUseCase(
        get_bidon_repository(db), get_proposal_repository(db), event_bus
    ).execute(request_data.bidon_id)


@router.post("/confirm-weighing")
def confirm_weighing(
    request_data: ConfirmWeighingRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Operator confirms weighing decision"""
    use_case = ConfirmWeighingUseCase(
        get_bidon_repository(db), get_proposal_repository(db), get_commande_repository(db), event_bus
    )
    return use_case.execute(
        request_data.proposal_id, request_data.operator_choice,
        request_data.override_comment, current_user.operator_id
    )


@router.post("/operator-confirm-results")
def operator_confirm_results(
    request_body: ConfirmResultsRequest,
    commande_id: str = Query(..., min_length=1, max_length=50),
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Confirm all the weighing results of an order, with optional manual decisions"""
    use_case = OperatorConfirmResultsUseCase(
        get_bidon_repository(db), get_commande_repository(db), event_bus
    )
    return use_case.execute(
        commande_id=commande_id,
        operator_id=current_user.operator_id,
        overrides=[o.model_dump() for o in request_body.overrides or []]
    )


@router.post("/override")
def override_result(
    request_data: OverrideItem,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Manual decision on one weighed bidon, with its reason"""
    bidon_repo = get_bidon_repository(db)
    bidon = bidon_repo.get_by_id(request_data.bidon_id)
    if not bidon:
        raise BidonNotFoundError(f"Bidon {request_data.bidon_id} introuvable")
    bidon.confirm_weighing_result(current_user.operator_id, request_data.status, request_data.reason)
    bidon_repo.save(bidon)
    refresh_commande(get_commande_repository(db), bidon_repo, bidon.cmd_id)
    label = "accepté" if bidon.is_conforme else "refusé"
    return {
        "success": True,
        "bidon_id": bidon.bidon_id,
        "statut": bidon.statut.value,
        "conformity_source": bidon.conformity_source,
        "message": f"Bidon {bidon.bidon_id} {label} par décision manuelle"
    }