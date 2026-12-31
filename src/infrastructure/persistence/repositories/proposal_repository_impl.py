"""
ProposalRepositoryImpl - Proposal (Operator Decisions) Persistence Implementation
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from src.domain.entities.proposal import Proposal, ProposalStatus, ProposalType
from src.domain.repositories.proposal_repository import ProposalRepository
from src.infrastructure.persistence.sqlalchemy.models import ProposalModel


class ProposalRepositoryImpl(ProposalRepository):
    """Proposal database access implementation"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def _to_entity(self, model: ProposalModel) -> Proposal:
        """Convert ProposalModel to Proposal entity"""
        if not model:
            return None
        
        # Parse context from proposed_value JSON or build legacy context
        import json
        context = {}
        try:
            # Try to parse as JSON context dict
            if model.proposed_value and model.proposed_value.startswith('{'):
                context = json.loads(model.proposed_value)
            else:
                # Legacy format: create minimal context
                context = {
                    'proposed_value': model.proposed_value,
                    'bidon_id': model.bidon_id,
                    'commande_id': model.commande_id,
                }
        except (json.JSONDecodeError, AttributeError):
            # Fallback to legacy context
            context = {
                'proposed_value': model.proposed_value,
                'bidon_id': model.bidon_id,
                'commande_id': model.commande_id,
            }
        
        proposal = Proposal(
            proposal_id=model.proposal_id,
            proposal_type=ProposalType(model.proposal_type) if model.proposal_type else ProposalType.WEIGHING_CONFORMITY,
            context=context,
            description=context.get("description") or "Proposition du système"
        )
        
        # Set read-only fields
        proposal._statut = ProposalStatus(model.statut) if model.statut else ProposalStatus.PENDING
        proposal._operator_id_response = model.operator_id
        proposal._response_timestamp = model.date_confirmed
        proposal._created_at = model.date_created or datetime.now()
        proposal._rejection_reason = model.comment
        
        return proposal
    
    def _to_model(self, proposal: Proposal) -> ProposalModel:
        """Convert Proposal entity to ProposalModel"""
        import json
        
        model = ProposalModel()
        model.proposal_id = proposal.proposal_id
        model.proposal_type = proposal.proposal_type.value if hasattr(proposal.proposal_type, 'value') else str(proposal.proposal_type)
        
        # Serialize context dict to JSON string for proposed_value
        try:
            model.proposed_value = json.dumps(
                {**proposal.context, "description": proposal.description}, ensure_ascii=False
            )
        except (TypeError, AttributeError):
            model.proposed_value = str(proposal.context)
        
        # Extract optional fields from context
        context = proposal.context or {}
        model.bidon_id = context.get('bidon_id')
        model.commande_id = context.get('commande_id')
        
        model.operator_id = proposal.operator_id_response
        model.statut = proposal.statut.value if hasattr(proposal.statut, 'value') else str(proposal.statut)
        model.date_created = proposal.created_at
        model.date_confirmed = proposal.response_timestamp
        model.comment = proposal.rejection_reason
        if proposal.is_confirmed():
            model.operator_choice = getattr(proposal, "operator_choice", None) or "A"
            model.comment = getattr(proposal, "comment", None)
        
        return model
    
    def save(self, proposal: Proposal) -> Proposal:
        """Persist a proposal to database"""
        model = self._to_model(proposal)
        
        existing = self.session.query(ProposalModel).filter_by(proposal_id=proposal.proposal_id).first()
        if existing:
            for key, value in model.__dict__.items():
                if not key.startswith('_'):
                    setattr(existing, key, value)
            self.session.merge(existing)
        else:
            self.session.add(model)
        
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return self._to_entity(model)

    def get_by_id(self, proposal_id: str) -> Optional[Proposal]:
        """Retrieve proposal by ID"""
        model = self.session.query(ProposalModel).filter_by(proposal_id=proposal_id).first()
        return self._to_entity(model) if model else None
    
    def find_by_commande(self, cmd_id: str) -> List[Proposal]:
        """Find all proposals for a commande"""
        models = self.session.query(ProposalModel).filter_by(commande_id=cmd_id).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_bidon(self, bidon_id: str) -> List[Proposal]:
        """Find all proposals involving a specific bidon"""
        models = self.session.query(ProposalModel).filter_by(bidon_id=bidon_id).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_status(self, status: ProposalStatus) -> List[Proposal]:
        """Find proposals by status"""
        status_str = status.value if hasattr(status, 'value') else str(status)
        models = self.session.query(ProposalModel).filter_by(statut=status_str).all()
        return [self._to_entity(m) for m in models]
    
    def find_by_type(self, proposal_type: ProposalType) -> List[Proposal]:
        """Find proposals by type"""
        type_str = proposal_type.value if hasattr(proposal_type, 'value') else str(proposal_type)
        models = self.session.query(ProposalModel).filter_by(proposal_type=type_str).all()
        return [self._to_entity(m) for m in models]
    
    def find_pending_for_commande(self, cmd_id: str) -> List[Proposal]:
        """Find all PENDING proposals for a commande"""
        models = self.session.query(ProposalModel).filter(
            ProposalModel.commande_id == cmd_id,
            ProposalModel.statut == ProposalStatus.PENDING.value
        ).all()
        return [self._to_entity(m) for m in models]
    
    def update_status(self, proposal_id: str, new_status: ProposalStatus) -> bool:
        """Update proposal status"""
        model = self.session.query(ProposalModel).filter_by(proposal_id=proposal_id).first()
        if not model:
            return False
        
        status_str = new_status.value if hasattr(new_status, 'value') else str(new_status)
        model.statut = status_str
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True

    def confirm(self, proposal_id: str, operator_id: str, choice: str, comment: Optional[str] = None) -> bool:
        """Confirm a proposal with operator choice"""
        model = self.session.query(ProposalModel).filter_by(proposal_id=proposal_id).first()
        if not model:
            return False
        
        model.operator_choice = choice
        model.comment = comment
        model.operator_id = operator_id
        model.statut = ProposalStatus.CONFIRMED.value
        model.date_confirmed = datetime.now()
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True

    def reject(self, proposal_id: str, operator_id: str, reason: str) -> bool:
        """Reject a proposal"""
        model = self.session.query(ProposalModel).filter_by(proposal_id=proposal_id).first()
        if not model:
            return False
        
        model.operator_id = operator_id
        model.comment = reason
        model.statut = ProposalStatus.REJECTED.value
        model.date_confirmed = datetime.now()
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True

    def count_pending(self) -> int:
        """Count total pending proposals"""
        return self.session.query(ProposalModel).filter_by(
            statut=ProposalStatus.PENDING.value
        ).count()
