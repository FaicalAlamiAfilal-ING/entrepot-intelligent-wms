"""
FastAPI Application Entry Point

Combines all routes and initializes the application.
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from contextlib import asynccontextmanager
from pathlib import Path
from slowapi.errors import RateLimitExceeded
import logging

from src.presentation.api.dependencies import get_event_bus
from src.presentation.api.limiter import limiter
from src.presentation.api.v1.endpoints import (
    auth, dashboard, monitoring, placement, reception, sortie, weighing,
)
from src.infrastructure.event_handlers.handlers_registry import initialize_handlers
from src.infrastructure.sensor_simulator import simulator
from src.infrastructure.startup import prepare_database
from src.shared.exceptions import (
    NotFoundError, OperatorPermissionDeniedError, PIQWMSException,
)

logger = logging.getLogger("piq_wms")
FRONTEND_DIR = (Path(__file__).resolve().parents[1] / "frontend").resolve()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup, clean up on shutdown."""
    prepare_database()
    event_bus = get_event_bus()
    if not getattr(app.state, "handlers_ready", False):
        initialize_handlers(event_bus)
        app.state.handlers_ready = True
    print("[OK] Base de données, zones et événements prêts")
    yield
    simulator.stop()


# Create FastAPI app
app = FastAPI(
    title="PIQ WMS v2",
    description="Gestion d'entrepôt (projet académique) - Clean Architecture",
    version="2.0.0",
    docs_url="/api-docs",
    redoc_url="/api-redoc",
    lifespan=lifespan,
)

app.state.limiter = limiter


# ---------------------------------------------------------------------------
# Erreurs : un seul endroit pour toute l'application
# ---------------------------------------------------------------------------

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """Handle rate limit exceeded errors"""
    return JSONResponse(
        status_code=429,
        content={"detail": "Trop d'essais de connexion. Attendez une minute puis réessayez."}
    )


@app.exception_handler(PIQWMSException)
async def business_error_handler(request: Request, exc: PIQWMSException):
    """Règle métier non respectée : message clair pour l'utilisateur"""
    if isinstance(exc, NotFoundError) or type(exc).__name__.endswith("NotFoundError"):
        code = 404
    elif isinstance(exc, OperatorPermissionDeniedError):
        code = 403
    else:
        code = 400
    return JSONResponse(status_code=code, content={"detail": str(exc)})


FIELD_LABELS = {
    "quantity_kg": "Quantité", "date_souhaitee": "Date souhaitée", "weight_kg": "Poids",
    "damage_reason": "Raison du dommage", "reason": "Raison", "bidon_id": "Bidon",
    "bidon_ids": "Bidons", "target_kg": "Quantité", "username": "Identifiant",
    "password": "Mot de passe", "zone_id": "Zone", "interval": "Intervalle",
}


def _explain(error: dict) -> str:
    """Turn a technical validation error into a sentence"""
    name = str(error["loc"][-1]) if error.get("loc") else ""
    label, context = FIELD_LABELS.get(name, name), error.get("ctx") or {}
    kind = error["type"]
    if kind == "missing":
        return f"{label} : information obligatoire"
    if kind == "string_too_short":
        return f"{label} : {context['min_length']} caractères minimum"
    if kind == "string_too_long":
        return f"{label} : {context['max_length']} caractères maximum"
    if kind == "greater_than":
        return f"{label} : doit être supérieur à {context['gt']:g}"
    if kind == "greater_than_equal":
        return f"{label} : {context['ge']:g} minimum"
    if kind == "less_than_equal":
        return f"{label} : {context['le']:g} maximum"
    if kind == "value_error":
        return str(context.get("error", error["msg"]))
    return f"{label} : valeur incorrecte"


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Donnée manquante ou incorrecte"""
    return JSONResponse(
        status_code=422, content={"detail": " ; ".join(_explain(e) for e in exc.errors())}
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    """Vrai problème technique : détail dans le journal du serveur, pas dans la page"""
    logger.error("Erreur sur %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur"})

# BUG-08 FIX: allow_credentials=True with allow_origins=["*"] violates the CORS spec
# (browsers reject credentialed wildcard CORS). Use allow_origins with specific origins
# or drop allow_credentials. For a dev environment without credentials, omit it entirely.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers with API v1 prefix (MUST be before catch-all route)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(reception.router, prefix="/api/v1")
app.include_router(weighing.router, prefix="/api/v1")
app.include_router(placement.router, prefix="/api/v1")
app.include_router(monitoring.router, prefix="/api/v1")
app.include_router(sortie.router, prefix="/api/v1")


# BUG-09 FIX: /health must be declared BEFORE the /{path:path} catch-all,
# otherwise FastAPI routes /health to serve_frontend instead of this handler.
@app.get("/health")
def health():
    """Health check endpoint"""
    return {"status": "healthy"}


# Login page route
@app.get("/login", include_in_schema=False)
def login_page():
    """Serve login page"""
    return FileResponse(FRONTEND_DIR / "login.html", media_type="text/html")

# Serve static files with correct MIME types
# (Windows mimetypes registry can serve .css as text/plain, breaking styles)
_MIME_MAP = {
    ".css": "text/css",
    ".js": "application/javascript",
    ".html": "text/html",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


@app.get("/{path:path}", include_in_schema=False)
def serve_frontend(path: str):
    """Serve frontend files, or index.html for the application pages"""
    if path == "api" or path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Adresse inconnue")
    
    # Security: only files inside the frontend folder
    file_path = (FRONTEND_DIR / path).resolve()
    if path and file_path.is_relative_to(FRONTEND_DIR) and file_path.is_file():
        return FileResponse(
            file_path, media_type=_MIME_MAP.get(file_path.suffix.lower()),
            headers={"Cache-Control": "no-cache"}
        )
    if Path(path).suffix:
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    return FileResponse(
        FRONTEND_DIR / "index.html", media_type="text/html", headers={"Cache-Control": "no-cache"}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.presentation.api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )
