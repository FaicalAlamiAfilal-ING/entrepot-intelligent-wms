"""Journal des actions : chaque action (POST) est notée dans la table audit_logs"""

import json

from fastapi import Depends, Request
from starlette.concurrency import run_in_threadpool

from src.infrastructure.audit_logger import AuditLogger
from src.infrastructure.auth.permissions import CurrentUser, get_current_user
from src.infrastructure.persistence.sqlalchemy.database import SessionLocal

ID_FIELDS = ("bidon_id", "bl_id", "commande_id", "alert_id", "zone_id", "proposal_id")


def _write(request: Request, user: CurrentUser, body: dict, status: str):
    db = SessionLocal()
    try:
        route = request.scope.get("route")
        field = next((f for f in ID_FIELDS if body.get(f)), None)
        client = request.client
        AuditLogger.log_action(
            db=db,
            action=AuditLogger.ACTION_BUSINESS,
            current_user=user,
            endpoint=request.url.path,
            method=request.method,
            ip_address=client.host if client else None,
            resource_type=field,
            resource_id=str(body[field]) if field else None,
            details={"action": getattr(route, "name", None), "donnees": body},
            status=status
        )
    finally:
        db.close()


async def audit_action(request: Request, current_user: CurrentUser = Depends(get_current_user)):
    """Router dependency: log who did what, and whether it worked"""
    if request.method != "POST":
        yield
        return
    body = {**request.query_params, **request.path_params}
    raw = await request.body()
    if raw and len(raw) < 20000:
        try:
            data = json.loads(raw)
            body.update(data if isinstance(data, dict) else {})
        except ValueError:
            pass
    try:
        yield
    except Exception:
        await run_in_threadpool(_write, request, current_user, body, "failure")
        raise
    await run_in_threadpool(_write, request, current_user, body, "success")