"""Authentication endpoints - login, logout, token refresh"""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.infrastructure.audit_logger import AuditLogger
from src.infrastructure.auth.jwt_handler import ACCESS_TOKEN_EXPIRE_MINUTES, create_access_token
from src.infrastructure.auth.password_handler import verify_password
from src.infrastructure.auth.permissions import CurrentUser, get_current_user
from src.infrastructure.persistence.sqlalchemy.models import OperatorModel
from src.presentation.api.dependencies import get_db
from src.presentation.api.limiter import LOGIN_RATE_LIMIT, limiter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["authentication"])


class LoginRequest(BaseModel):
    """Login request payload"""
    username: str = Field(..., min_length=1, max_length=100, description="Username")
    password: str = Field(..., min_length=1, max_length=200, description="Password")


class LoginResponse(BaseModel):
    """Login response with token and user info"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds
    user: dict


class UserInfo(BaseModel):
    """Current user information"""
    operator_id: str
    username: str
    role: str


def _session_for(operator: OperatorModel) -> LoginResponse:
    """New token for this operator"""
    user = {"operator_id": operator.operator_id, "username": operator.username, "role": operator.role}
    return LoginResponse(
        access_token=create_access_token(
            {"sub": operator.operator_id, "role": operator.role, "username": operator.username}
        ),
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user
    )


@router.post("/login", response_model=LoginResponse, summary="Authenticate user")
@limiter.limit(LOGIN_RATE_LIMIT)
def login(request: Request, credentials: LoginRequest, db: Session = Depends(get_db)):
    """
    Authenticate user with username and password.
    
    Returns JWT access token for subsequent API calls.
    """
    ip_address = request.client.host if request.client else None
    operator = db.query(OperatorModel).filter_by(username=credentials.username.strip()).first()
    valid = bool(
        operator and operator.password_hash
        and verify_password(credentials.password, operator.password_hash)
    )
    AuditLogger.log_login(db, credentials.username.strip(), ip_address, success=valid)
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiant ou mot de passe incorrect",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _session_for(operator)


@router.post("/logout", summary="Logout current user")
def logout(
    request: Request,
    current_user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Note the logout. The browser then forgets its token."""
    AuditLogger.log_logout(db, current_user, request.client.host if request.client else None)
    return {"message": "Déconnexion effectuée"}


@router.get("/me", response_model=UserInfo, summary="Get current user info")
def get_current_user_info(current_user: CurrentUser = Depends(get_current_user)):
    """Get information about the currently authenticated user."""
    return UserInfo(
        operator_id=current_user.operator_id, username=current_user.username, role=current_user.role
    )


@router.post("/refresh", response_model=LoginResponse, summary="Refresh access token")
def refresh_token(
    current_user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Refresh the access token for the current user."""
    operator = db.query(OperatorModel).filter_by(operator_id=current_user.operator_id).first()
    if not operator:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utilisateur introuvable")
    return _session_for(operator)