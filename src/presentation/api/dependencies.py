"""
Dependency Injection for FastAPI

Provides:
- Database sessions
- Repositories (both abstract interfaces and concrete implementations)
- Event bus singleton
- Current operator context

Use these functions with FastAPI's Depends() in route handlers.
"""

from typing import Generator
from sqlalchemy.orm import Session

from src.infrastructure.persistence.sqlalchemy.database import SessionLocal, engine
from src.infrastructure.persistence.sqlalchemy.models import Base
from src.infrastructure.event_handlers.event_bus import EventBus
from src.infrastructure.persistence.repositories.bidon_repository_impl import BidonRepositoryImpl
from src.infrastructure.persistence.repositories.commande_repository_impl import CommandeRepositoryImpl
from src.infrastructure.persistence.repositories.zone_repository_impl import ZoneRepositoryImpl
from src.infrastructure.persistence.repositories.proposal_repository_impl import ProposalRepositoryImpl
from src.infrastructure.persistence.repositories.alert_repository_impl import AlertRepositoryImpl
from src.infrastructure.persistence.repositories.operator_repository_impl import OperatorRepositoryImpl
from src.infrastructure.persistence.repositories.sensor_reading_repository_impl import SensorReadingRepositoryImpl
from src.infrastructure.persistence.repositories.temp_zone_state_repository_impl import TempZoneStateRepositoryImpl


# ===========================================================================
# DATABASE SESSION
# ===========================================================================

def get_db() -> Generator[Session, None, None]:
    """
    Get database session for route
    
    Usage in FastAPI:
        @router.get("/bidons")
        def get_bidons(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ===========================================================================
# EVENT BUS (Singleton)
# ===========================================================================

_event_bus_instance: EventBus = EventBus()  # Eagerly initialized — no lazy-init race condition


def get_event_bus() -> EventBus:
    """
    Get singleton event bus

    The event bus is initialized once at module load and reused across all requests.
    Handles pub/sub for domain events.

    Usage in FastAPI:
        @router.post("/weighing/confirm")
        def confirm_weighing(
            db: Session = Depends(get_db),
            event_bus: EventBus = Depends(get_event_bus)
        ):
            ...
    """
    return _event_bus_instance


def init_event_bus() -> None:
    """
    No-op — event bus is initialized eagerly at module level.
    Kept for backward compatibility.
    """
    pass


# ===========================================================================
# REPOSITORY DEPENDENCIES
# ===========================================================================
# These are functions that FastAPI will call via Depends() to provide
# repository instances to route handlers. Each repository is instantiated
# with the database session, allowing clean separation of concerns.

def get_bidon_repository(db: Session) -> BidonRepositoryImpl:
    """
    Get bidon repository
    
    Usage:
        @router.post("/reception/receive")
        def receive_bidons(
            db: Session = Depends(get_db),
            bidon_repo = Depends(get_bidon_repository)
        ):
            ...
    """
    return BidonRepositoryImpl(db)


def get_commande_repository(db: Session) -> CommandeRepositoryImpl:
    """Get commande repository"""
    return CommandeRepositoryImpl(db)


def get_zone_repository(db: Session) -> ZoneRepositoryImpl:
    """Get zone repository"""
    return ZoneRepositoryImpl(db)


def get_proposal_repository(db: Session) -> ProposalRepositoryImpl:
    """Get proposal repository"""
    return ProposalRepositoryImpl(db)


def get_alert_repository(db: Session) -> AlertRepositoryImpl:
    """Get alert repository"""
    return AlertRepositoryImpl(db)


def get_operator_repository(db: Session) -> OperatorRepositoryImpl:
    """Get operator repository"""
    return OperatorRepositoryImpl(db)


def get_sensor_reading_repository(db: Session) -> SensorReadingRepositoryImpl:
    """Get sensor reading repository (history)"""
    return SensorReadingRepositoryImpl(db)


def get_temp_zone_state_repository(db: Session) -> TempZoneStateRepositoryImpl:
    """Get temporary zone state repository (Z00 lifecycle)"""
    return TempZoneStateRepositoryImpl(db)


# ===========================================================================
# INITIALIZATION
# ===========================================================================

def initialize_database() -> None:
    """
    Initialize database on application startup
    Creates all tables if they don't exist
    
    Call this in main.py:
        from src.presentation.api.dependencies import initialize_database
        
        @app.on_event("startup")
        def startup_event():
            initialize_database()
    """
    Base.metadata.create_all(bind=engine)


def reset_database() -> None:
    """
    DANGER: Drop and recreate all tables
    
    Use only in development/testing!
    
    Call this to clean slate:
        from src.presentation.api.dependencies import reset_database
        reset_database()
    """
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
