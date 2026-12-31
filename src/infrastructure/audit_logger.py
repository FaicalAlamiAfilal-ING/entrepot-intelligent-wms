"""Audit logging service for tracking user actions"""
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
import json
import logging

from src.infrastructure.persistence.sqlalchemy.models import AuditLogModel
from src.infrastructure.auth.permissions import CurrentUser

logger = logging.getLogger(__name__)


class AuditLogger:
    """Service for logging audit events to the database"""
    
    # Action types
    ACTION_LOGIN = "LOGIN"
    ACTION_LOGOUT = "LOGOUT"
    ACTION_LOGIN_FAILED = "LOGIN_FAILED"
    ACTION_CREATE = "CREATE"
    ACTION_UPDATE = "UPDATE"
    ACTION_DELETE = "DELETE"
    ACTION_VIEW = "VIEW"
    ACTION_DOWNLOAD = "DOWNLOAD"
    ACTION_UPLOAD = "UPLOAD"
    ACTION_BUSINESS = "ACTION"
    
    @staticmethod
    def log(
        db: Session,
        action: str,
        endpoint: Optional[str] = None,
        method: Optional[str] = None,
        current_user: Optional[CurrentUser] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        status: str = "success",
        username: Optional[str] = None
    ):
        """Log an audit event to the database (never blocks the action itself)"""
        try:
            audit_log = AuditLogModel(
                timestamp=datetime.now(),
                operator_id=current_user.operator_id if current_user else None,
                username=current_user.username if current_user else username,
                action=action,
                endpoint=endpoint,
                method=method,
                ip_address=ip_address,
                user_agent=user_agent,
                resource_type=resource_type,
                resource_id=resource_id,
                details=json.dumps(details, ensure_ascii=False, default=str) if details else None,
                status=status
            )
            db.add(audit_log)
            db.commit()
        except Exception as e:
            logger.error(f"Failed to write audit log: {e}")
            db.rollback()
    
    @staticmethod
    def log_login(db: Session, username: str, ip_address: Optional[str] = None, success: bool = True):
        """Log a login attempt"""
        AuditLogger.log(
            db=db,
            action=AuditLogger.ACTION_LOGIN if success else AuditLogger.ACTION_LOGIN_FAILED,
            username=username,
            ip_address=ip_address,
            details={"username": username},
            status="success" if success else "failure"
        )
    
    @staticmethod
    def log_logout(db: Session, current_user: CurrentUser, ip_address: Optional[str] = None):
        """Log a logout"""
        AuditLogger.log(
            db=db,
            action=AuditLogger.ACTION_LOGOUT,
            current_user=current_user,
            ip_address=ip_address,
            details={"username": current_user.username}
        )
    
    @staticmethod
    def log_action(
        db: Session,
        action: str,
        current_user: CurrentUser,
        endpoint: str,
        method: str,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        status: str = "success"
    ):
        """Log a general action"""
        AuditLogger.log(
            db=db,
            action=action,
            endpoint=endpoint,
            method=method,
            current_user=current_user,
            ip_address=ip_address,
            user_agent=user_agent,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            status=status
        )
