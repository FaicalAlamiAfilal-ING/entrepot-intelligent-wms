"""Suivi des bidons non conformes et des retours au fournisseur"""

from datetime import datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from src.infrastructure.persistence.sqlalchemy.models import NonConformesTrackingModel, ReturnProcedureModel


class ReturnRepositoryImpl:
    """Tables non_conformes_tracking and return_procedures"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def _commit(self):
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
    
    def track(self, bidons: list, operator_id: str) -> None:
        """One line per bidon entering Z07"""
        for bidon in bidons:
            self.session.add(NonConformesTrackingModel(
                bidon_id=bidon.bidon_id,
                bl_id=bidon.bl_id,
                operator_id=operator_id,
                reason=self.reason_of(bidon),
                pesee_timestamp=bidon.date_pesee or datetime.now(),
                current_status="in_red_zone"
            ))
        self._commit()
    
    def close_return(self, bidons: list, operator_id: str, summary: str) -> str:
        """Record the return of these bidons to the supplier"""
        now = datetime.now()
        procedure = ReturnProcedureModel(
            procedure_id=f"RET-{uuid4().hex[:8].upper()}",
            bidon_ids=",".join(b.bidon_id for b in bidons),
            operator_id=operator_id,
            reason_summary=summary,
            status="completed",
            date_initiated=now,
            date_completed=now
        )
        self.session.add(procedure)
        self.session.query(NonConformesTrackingModel).filter(
            NonConformesTrackingModel.bidon_id.in_([b.bidon_id for b in bidons])
        ).update({"current_status": "returned"}, synchronize_session=False)
        self._commit()
        return procedure.procedure_id
    
    def list_returns(self, limit: int = 50) -> list:
        """Latest returns first"""
        return self.session.query(ReturnProcedureModel).order_by(
            ReturnProcedureModel.date_initiated.desc()
        ).limit(limit).all()
    
    @staticmethod
    def reason_of(bidon) -> str:
        """Reason of the refusal in plain words"""
        if bidon.conformity_reason:
            return bidon.conformity_reason
        too_light = (bidon.poids_reel_kg or 0) < bidon.poids_declare_kg
        return "Poids trop faible" if too_light else "Poids trop élevé"