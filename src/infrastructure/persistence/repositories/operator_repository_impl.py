"""
OperatorRepositoryImpl - Operator (User) Persistence Implementation
"""

from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from src.domain.entities.operator import Operator
from src.shared.constants import OperatorRole
from src.domain.repositories.operator_repository import OperatorRepository
from src.infrastructure.persistence.sqlalchemy.models import OperatorModel


class OperatorRepositoryImpl(OperatorRepository):
    """Operator database access implementation"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def _to_entity(self, model: OperatorModel) -> Operator:
        """Convert OperatorModel to Operator entity"""
        if not model:
            return None
        
        operator = Operator(
            operator_id=model.operator_id,
            name=model.username,
            role=OperatorRole(model.role) if model.role else OperatorRole.WAREHOUSE
        )

        # Set read-only fields
        operator._created_at = model.date_created or datetime.now()
        operator._password_hash = model.password_hash
        
        return operator
    
    def _to_model(self, operator: Operator) -> OperatorModel:
        """Convert Operator entity to OperatorModel"""
        model = OperatorModel()
        model.operator_id = operator.operator_id
        model.username = operator.name
        model.role = operator.role.value if hasattr(operator.role, 'value') else str(operator.role)
        model.date_created = operator._created_at
        model.password_hash = getattr(operator, '_password_hash', None)
        
        return model
    
    def save(self, operator: Operator) -> Operator:
        """Persist an operator to database"""
        model = self._to_model(operator)
        
        existing = self.session.query(OperatorModel).filter_by(operator_id=operator.operator_id).first()
        if existing:
            existing.role = model.role
            existing.username = model.username
            if model.password_hash:
                existing.password_hash = model.password_hash
            self.session.merge(existing)
        else:
            self.session.add(model)
        
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return self._to_entity(model)

    def get_by_id(self, operator_id: str) -> Optional[Operator]:
        """Retrieve operator by ID"""
        model = self.session.query(OperatorModel).filter_by(operator_id=operator_id).first()
        return self._to_entity(model) if model else None
    
    def get_by_username(self, username: str) -> Optional[Operator]:
        """Retrieve operator by username"""
        model = self.session.query(OperatorModel).filter_by(username=username).first()
        return self._to_entity(model) if model else None
    
    def find_by_role(self, role: OperatorRole) -> List[Operator]:
        """Find all operators with a specific role"""
        role_str = role.value if hasattr(role, 'value') else str(role)
        models = self.session.query(OperatorModel).filter_by(role=role_str).all()
        return [self._to_entity(m) for m in models]
    
    def find_all_active(self) -> List[Operator]:
        """Find all active operators"""
        models = self.session.query(OperatorModel).all()
        return [self._to_entity(m) for m in models]
    
    def update_role(self, operator_id: str, new_role: OperatorRole) -> bool:
        """Update operator role"""
        model = self.session.query(OperatorModel).filter_by(operator_id=operator_id).first()
        if not model:
            return False
        
        role_str = new_role.value if hasattr(new_role, 'value') else str(new_role)
        model.role = role_str
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True

    def deactivate(self, operator_id: str) -> bool:
        """Deactivate an operator (deletes from DB since no is_active column)"""
        model = self.session.query(OperatorModel).filter_by(operator_id=operator_id).first()
        if not model:
            return False

        self.session.delete(model)
        try:
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise
        return True
    
    def count_by_role(self, role: OperatorRole) -> int:
        """Count operators with a specific role"""
        role_str = role.value if hasattr(role, 'value') else str(role)
        return self.session.query(OperatorModel).filter_by(role=role_str).count()
