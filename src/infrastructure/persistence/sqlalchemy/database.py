"""
Database Connection & Session Management
Handles SQLite connection and session factory
"""

import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from src.infrastructure.persistence.sqlalchemy.models import Base
from src.shared.env import PROJECT_ROOT

# Database URL (SQLite) - from environment / .env, or a file at the project root
DATABASE_URL = os.getenv(
    "DATABASE_URL", f"sqlite:///{(PROJECT_ROOT / 'wms_database.db').as_posix()}"
)

# PERF-01 FIX: NullPool creates a fresh connection per request and closes it
# immediately after, which is the safe choice for SQLite file DBs running
# under a threaded server (uvicorn).
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=NullPool,
    echo=False  # Set to True for SQL debugging
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def add_missing_columns() -> list[str]:
    """
    Mise à niveau douce d'une base SQLite existante : ajoute les colonnes
    nouvelles (toutes facultatives) sans toucher aux données déjà présentes.
    """
    added = []
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name not in existing_tables:
                continue
            present = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name not in present and column.nullable:
                    sql_type = column.type.compile(dialect=engine.dialect)
                    conn.execute(text(
                        f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {sql_type}'
                    ))
                    added.append(f"{table.name}.{column.name}")
    return added


def init_db():
    """
    Initialize database - create all tables if they don't exist
    Call this on application startup
    """
    Base.metadata.create_all(bind=engine)
    add_missing_columns()


def drop_db():
    """
    Drop all tables - FOR TESTING ONLY
    WARNING: This deletes all data!
    """
    Base.metadata.drop_all(bind=engine)