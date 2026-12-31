"""Prépare la base de données : tables, compteurs de références, zones"""

from src.infrastructure.persistence.repositories.zone_repository_impl import ZoneRepositoryImpl
from src.infrastructure.persistence.sqlalchemy.database import SessionLocal, init_db
from src.infrastructure.reference_generator import ReferenceGenerator


def prepare_database() -> None:
    """Safe to call at every start: existing data is kept"""
    init_db()
    db = SessionLocal()
    try:
        ReferenceGenerator.init_db(db)
        zone_repo = ZoneRepositoryImpl(db)
        zone_repo.initialize_zones()
        zone_repo.recount()  # les compteurs repartent toujours du stock réel
    finally:
        db.close()