"""
Role-based access control (RBAC)

- purchasing (achats)   : réception (bons de commande, livraisons)
- warehouse (entrepôt)  : pesée, placement, surveillance, sortie
- admin                 : tout
La consultation est ouverte à toute personne connectée.
"""
from enum import Enum
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.infrastructure.auth.jwt_handler import verify_token

security = HTTPBearer(auto_error=False)


class Role(str, Enum):
    """User roles in the system"""
    ADMIN = "admin"
    OPERATOR = "warehouse"
    PURCHASING = "purchasing"


ROLE_LABELS = {Role.ADMIN: "administration", Role.OPERATOR: "entrepôt", Role.PURCHASING: "achats"}


class CurrentUser:
    """Current authenticated user"""
    def __init__(self, operator_id: str, username: str, role: str):
        self.operator_id = operator_id
        self.username = username
        self.role = role


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> CurrentUser:
    """
    Dependency to get the current authenticated user from JWT token.
    Reads user info directly from the JWT payload (no DB lookup per request).
    """
    if not credentials:
        raise _unauthorized("Connexion nécessaire")
    payload = verify_token(credentials.credentials)
    if not payload or not payload.get("sub") or not payload.get("role"):
        raise _unauthorized("Session expirée ou invalide : reconnectez-vous")
    return CurrentUser(
        operator_id=payload["sub"], username=payload.get("username", ""), role=payload["role"]
    )


def require_any_role(*roles: Role):
    """Dependency to require any of the specified roles (admin is always accepted)"""
    allowed = {Role.ADMIN.value, *(r.value for r in roles)}
    labels = " ou ".join(ROLE_LABELS[r] for r in roles)
    
    def role_checker(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role.lower() not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Action réservée au rôle {labels} : votre compte peut seulement consulter cette page"
            )
        return current_user
    return role_checker


def require_role(required_role: Role):
    """Dependency factory to require a specific role (admin is always accepted)"""
    return require_any_role(required_role)


require_warehouse = require_any_role(Role.OPERATOR)
require_purchasing = require_any_role(Role.PURCHASING)