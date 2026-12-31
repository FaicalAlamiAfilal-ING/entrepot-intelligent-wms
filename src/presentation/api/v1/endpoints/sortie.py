"""
FastAPI Endpoints - Sortie Workflow

Choix des bidons (le plus ancien d'abord), tableau Kanban, sortie et dommages.
"""

from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from src.application.use_cases.sortie.confirm_sortie_use_case import ConfirmSortieUseCase
from src.application.use_cases.sortie.handle_damage_use_case import HandleDamageUseCase
from src.application.use_cases.sortie.process_kanban_use_case import ProcessKanbanUseCase
from src.application.use_cases.sortie.select_bidons_fifo_use_case import SelectBidonsFIFOUseCase
from src.application.use_cases.sortie.update_kanban_use_case import UpdateKanbanUseCase
from src.infrastructure.auth.permissions import CurrentUser, get_current_user, require_warehouse
from src.presentation.api.audit import audit_action
from src.presentation.api.dependencies import (
    get_bidon_repository, get_commande_repository, get_db, get_event_bus,
    get_proposal_repository, get_zone_repository,
)
from src.shared.constants import BidonStatus, KanbanStep
from src.shared.exceptions import BidonNotFoundError

router = APIRouter(
    prefix="/sortie", tags=["sortie"],
    dependencies=[Depends(get_current_user), Depends(audit_action)]
)


class BidonListRequest(BaseModel):
    bidon_ids: List[str] = Field(..., min_length=1, max_length=1000)
    
    @field_validator("bidon_ids", mode="before")
    @classmethod
    def accept_text(cls, value):
        """Also accepts 'BID-1,BID-2'"""
        return [v for v in value.split(",") if v.strip()] if isinstance(value, str) else value


class UpdateKanbanRequest(BidonListRequest):
    new_status: str = Field(..., description="available | pending_exit | in_preparation")


class ConfirmSortieRequest(BidonListRequest):
    pass


class ReportDamageRequest(BaseModel):
    bidon_id: str = Field(..., min_length=1, max_length=50)
    damage_reason: str = Field(..., min_length=20, max_length=500)


class SelectBidonsRequest(BaseModel):
    target_kg: float = Field(..., gt=0, le=100000)
    atelier: str = Field("Production", min_length=1, max_length=100)


def _item(b) -> dict:
    return {
        "bidon_id": b.bidon_id,
        "commande_id": b.cmd_id,
        "bc_reference": b.bc_id,
        "bl_id": b.bl_id,
        "zone_id": b.zone_id or b.last_zone_id,
        "poids_reel_kg": b.poids_reel_kg,
        "poids_declare_kg": b.poids_declare_kg,
        "date_placement": b.fifo_date.isoformat(),
        "kanban_status": b.kanban_status or "available",
        "exited_at": b.date_sortie.isoformat() if b.date_sortie else None,
        "operator_id": b.sortie_operator_id
    }


def _exited(bidon_repo) -> list:
    """Bidons that left, latest first"""
    rows = bidon_repo.find_by_status(BidonStatus.EXITED)
    return sorted(rows, key=lambda b: b.date_sortie or datetime.min, reverse=True)


@router.get("/kanban/board")
def get_kanban_board(db: Session = Depends(get_db)):
    """Stock available in FIFO order + the columns of the board (exits of the last 7 days)"""
    bidon_repo = get_bidon_repository(db)
    stock = bidon_repo.find_conforme_in_stock()
    since = datetime.now() - timedelta(days=7)
    
    def step(name):
        return [_item(b) for b in stock if b.kanban_status == name]
    
    return {
        "success": True,
        "available": step(None),
        "columns": {
            "pending_exit": step(KanbanStep.PENDING_EXIT.value),
            "in_preparation": step(KanbanStep.IN_PREPARATION.value),
            "exited": [_item(b) for b in _exited(bidon_repo) if b.date_sortie and b.date_sortie >= since]
        }
    }


@router.post("/kanban/select-bidons-fifo-by-kg")
def select_bidons_fifo_by_kg(
    request_data: SelectBidonsRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Oldest bidons for the requested quantity (nothing moves before confirmation)"""
    kanban = ProcessKanbanUseCase(event_bus).execute(request_data.atelier, request_data.target_kg)
    selection = SelectBidonsFIFOUseCase(
        get_bidon_repository(db), get_proposal_repository(db), event_bus
    ).execute(kanban["kanban_id"], kanban["bidon_count_needed"])
    count, total = selection["bidon_count_selected"], selection["total_kg"]
    return {
        "success": True,
        "proposal_id": selection["proposal_id"],
        "kanban_id": kanban["kanban_id"],
        "target_kg": request_data.target_kg,
        "selected_kg": total,
        "selected_count": count,
        "selected_bidon_ids": selection["selected_bidon_ids"],
        "items": [_item(b) for b in selection["selected_bidons"]],
        "message": f"{count} bidon(s) choisi(s), les plus anciens d'abord ({f'{total:g}'.replace('.', ',')} kg)"
    }


@router.post("/kanban/update-status")
def update_kanban_status(
    request_data: UpdateKanbanRequest,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Move bidons on the board"""
    return UpdateKanbanUseCase(get_bidon_repository(db)).execute(request_data.bidon_ids, request_data.new_status)


@router.post("/kanban/confirm-sortie")
def confirm_sortie_kanban(
    request_data: ConfirmSortieRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """The bidons leave the warehouse"""
    return ConfirmSortieUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_commande_repository(db),
        get_proposal_repository(db), event_bus
    ).execute(request_data.bidon_ids, current_user.operator_id)


@router.get("/kanban/report")
def sortie_report(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)):
    """List of exits, latest first"""
    rows = _exited(get_bidon_repository(db))
    return {
        "success": True,
        "total": len(rows),
        "total_kg": round(sum(b.poids_reel_kg or b.poids_declare_kg for b in rows), 2),
        "count": len(rows[:limit]),
        "items": [_item(b) for b in rows[:limit]]
    }


@router.post("/damage/report")
def report_damage(
    request_data: ReportDamageRequest,
    db: Session = Depends(get_db),
    event_bus = Depends(get_event_bus),
    current_user: CurrentUser = Depends(require_warehouse),
):
    """Declare a damaged bidon (its place becomes free)"""
    return HandleDamageUseCase(
        get_bidon_repository(db), get_zone_repository(db), get_commande_repository(db), event_bus
    ).execute(request_data.bidon_id.strip(), request_data.damage_reason, current_user.operator_id)


@router.get("/damage/list")
def list_damages(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)):
    """Damaged bidons, latest first"""
    rows = get_bidon_repository(db).find_by_status(BidonStatus.DAMAGED)
    rows.sort(key=lambda b: b.date_dommage or datetime.min, reverse=True)
    return {
        "success": True,
        "total": len(rows),
        "count": len(rows[:limit]),
        "items": [
            {
                "bidon_id": b.bidon_id,
                "status": b.statut.value,
                "after_exit": b.date_sortie is not None,
                "reason": b.damage_reason or b.conformity_reason,
                "zone_id": b.last_zone_id,
                "operator_id": b.damage_operator_id,
                "updated_at": b.date_dommage.isoformat() if b.date_dommage else None
            }
            for b in rows[:limit]
        ]
    }


@router.get("/damage/history")
def damage_history(bidon_id: str = Query(..., min_length=1, max_length=50), db: Session = Depends(get_db)):
    """Life of one bidon, step by step"""
    b = get_bidon_repository(db).get_by_id(bidon_id)
    if not b:
        raise BidonNotFoundError(f"Bidon {bidon_id} introuvable")
    zone: Optional[str] = b.zone_id or b.last_zone_id
    steps = [
        ("Livré", b.created_at, b.bl_id),
        ("Pesé", b.date_pesee, f"{b.poids_reel_kg} kg"),
        ("Rangé", b.date_placement, f"zone {zone}"),
        ("Sorti", b.date_sortie, b.sortie_operator_id),
        ("Endommagé", b.date_dommage, b.damage_reason),
    ]
    return {
        "success": True,
        "bidon_id": bidon_id,
        "current_status": b.statut.value,
        "steps": [{"step": s, "date": d.isoformat(), "detail": t} for s, d, t in steps if d]
    }