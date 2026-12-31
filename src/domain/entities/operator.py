"""
Operator Entity - Represents a warehouse operator with specific role and permissions

Business Logic:
- Operator has a role (Achat, Entrepot, Admin)
- Role determines permissions (Achat can only create BC, etc.)
- Operator actions are tracked for audit trail
"""

from datetime import datetime
from typing import List

from src.shared.constants import OperatorRole, OperatorPermission, ROLE_PERMISSIONS
from src.shared.exceptions import OperatorPermissionDeniedError


class Operator:
    """
    Domain Entity: Operator (Warehouse Staff Member)
    
    Invariants:
    - operator_id is unique and immutable
    - role is one of: Achat, Entrepot, Admin
    - permissions are derived from role
    """
    
    def __init__(
        self,
        operator_id: str,
        name: str,
        role: OperatorRole,
    ):
        """Initialize an operator"""
        if not operator_id or len(operator_id.strip()) == 0:
            raise ValueError("operator_id cannot be empty")
        
        if not name or len(name.strip()) == 0:
            raise ValueError("name cannot be empty")
        
        self._operator_id = operator_id
        self._name = name
        self._role = role
        self._permissions = self._derive_permissions()
        self._created_at = datetime.now()
        self._last_action_at: datetime | None = None
    
    # ========================================================================
    # PROPERTIES (Read-only)
    # ========================================================================
    
    @property
    def operator_id(self) -> str:
        """Unique operator identifier"""
        return self._operator_id
    
    @property
    def name(self) -> str:
        """Operator name"""
        return self._name
    
    @property
    def role(self) -> OperatorRole:
        """Operator role"""
        return self._role
    
    @property
    def permissions(self) -> List[OperatorPermission]:
        """List of permissions for this operator"""
        return self._permissions.copy()
    
    @property
    def last_action_at(self) -> datetime | None:
        """Last action timestamp"""
        return self._last_action_at
    
    # ========================================================================
    # BUSINESS LOGIC METHODS
    # ========================================================================
    
    def _derive_permissions(self) -> List[OperatorPermission]:
        """Derive permissions from role"""
        return ROLE_PERMISSIONS.get(self._role, [])
    
    def can_perform(self, permission: OperatorPermission) -> bool:
        """
        Check if operator has permission to perform action
        
        Business Rule: Only certain roles can do certain things
        """
        return permission in self._permissions
    
    def assert_permission(self, permission: OperatorPermission) -> None:
        """
        Assert operator has permission, raise error if not
        
        Use in use cases to enforce access control
        """
        if not self.can_perform(permission):
            raise OperatorPermissionDeniedError(
                f"Operator {self._operator_id} ({self._role.value}) "
                f"does not have permission: {permission.value}"
            )
    
    def can_create_bc(self) -> bool:
        """Check if operator can create BC"""
        return self.can_perform(OperatorPermission.CREATE_BC)
    
    def can_upload_bl(self) -> bool:
        """Check if operator can upload BL"""
        return self.can_perform(OperatorPermission.UPLOAD_BL)
    
    def can_validate_weighing(self) -> bool:
        """Check if operator can confirm weighing"""
        return self.can_perform(OperatorPermission.VALIDATE_WEIGHING)
    
    def can_confirm_placement(self) -> bool:
        """Check if operator can confirm placement"""
        return self.can_perform(OperatorPermission.CONFIRM_PLACEMENT)
    
    def can_manage_alerts(self) -> bool:
        """Check if operator can manage environmental alerts"""
        return self.can_perform(OperatorPermission.MANAGE_ALERTS)
    
    def can_process_sortie(self) -> bool:
        """Check if operator can process sortie"""
        return self.can_perform(OperatorPermission.PROCESS_SORTIE)
    
    def record_action(self) -> None:
        """Record that operator performed an action (for audit trail)"""
        self._last_action_at = datetime.now()
    
    # ========================================================================
    # UTILITY METHODS
    # ========================================================================
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "operator_id": self._operator_id,
            "name": self._name,
            "role": self._role.value,
            "permissions": [p.value for p in self._permissions],
        }
    
    def __repr__(self) -> str:
        return f"Operator({self._operator_id}, {self._name}, {self._role.value})"
