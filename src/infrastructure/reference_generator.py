"""
Reference Generator Service
Handles sequential ID generation for BC and BL references with yearly prefixes.
Maintains counters in memory (thread-safe) and persists to database for recovery.
"""

import threading
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import text


class ReferenceGenerator:
    """
    Generates sequential references:
    - BC-MP001-2025-0001, BC-MP001-2025-0002, ...
    - BL-2025-0001, BL-2025-0002, ...
    
    Counters reset yearly (per year).
    Thread-safe with locks.
    """
    
    # Class-level locks for thread safety
    _bc_lock = threading.Lock()
    _bl_lock = threading.Lock()
    _bidon_lock = threading.Lock()
    
    # In-memory counters: {year: counter} or {year_month: counter}
    _bc_counters = {}  # BC counter per year
    _bl_counters = {}  # BL counter per year
    _bidon_counters = {}  # Bidon counter per month (YYYY-MM)

    # Database table name
    _TABLE_NAME = "reference_counter"
    
    @staticmethod
    def init_db(session: Session):
        """Create reference_counter table if not exists"""
        try:
            session.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {ReferenceGenerator._TABLE_NAME} (
                    id INTEGER PRIMARY KEY,
                    reference_type TEXT NOT NULL,
                    year INTEGER NOT NULL,
                    counter INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(reference_type, year)
                )
            """))
            session.commit()
        except Exception as e:
            print(f"Warning: Could not create reference_counter table: {e}")
            session.rollback()
    
    @staticmethod
    def _load_counters_from_db(session: Session, ref_type: str, year: int) -> int:
        """Load counter from database for given type and year"""
        try:
            result = session.execute(text(f"""
                SELECT counter FROM {ReferenceGenerator._TABLE_NAME}
                WHERE reference_type = :ref_type AND year = :year
            """), {"ref_type": ref_type, "year": year}).first()
            
            return result[0] if result else 0
        except Exception:
            return 0
    
    @staticmethod
    def _save_counter_to_db(session: Session, ref_type: str, year: int, counter: int):
        """Save counter to database"""
        try:
            session.execute(text(f"""
                INSERT INTO {ReferenceGenerator._TABLE_NAME} (reference_type, year, counter)
                VALUES (:ref_type, :year, :counter)
                ON CONFLICT(reference_type, year) DO UPDATE SET counter = :counter
            """), {"ref_type": ref_type, "year": year, "counter": counter})
            session.commit()
        except Exception as e:
            print(f"Warning: Could not save counter to database: {e}")
            session.rollback()
    
    @staticmethod
    def generate_bc_reference(session: Session, desired_date: datetime) -> str:
        """
        Generate BC reference: BC-MP001-YYYY-XXXX
        
        Args:
            session: SQLAlchemy session
            desired_date: Delivery date (used to extract year)
        
        Returns:
            str: BC reference like "BC-MP001-2025-0001"
        
        Example:
            First call:  BC-MP001-2025-0001
            Second call: BC-MP001-2025-0002
            Next year:   BC-MP001-2026-0001
        """
        year = desired_date.year
        
        with ReferenceGenerator._bc_lock:
            # Load current counter
            if year not in ReferenceGenerator._bc_counters:
                counter = ReferenceGenerator._load_counters_from_db(session, "BC", year)
                ReferenceGenerator._bc_counters[year] = counter
            
            # Increment counter
            ReferenceGenerator._bc_counters[year] += 1
            counter = ReferenceGenerator._bc_counters[year]
            
            # Save to DB for persistence
            ReferenceGenerator._save_counter_to_db(session, "BC", year, counter)
        
        # Format: BC-MP001-2025-0001
        return f"BC-MP001-{year}-{counter:04d}"
    
    @staticmethod
    def generate_bl_reference(session: Session, bl_date: datetime) -> str:
        """
        Generate BL reference: BL-YYYY-XXXX
        
        Args:
            session: SQLAlchemy session
            bl_date: BL date (used to extract year)
        
        Returns:
            str: BL reference like "BL-2025-0001"
        
        Example:
            First call:  BL-2025-0001
            Second call: BL-2025-0002
            Next year:   BL-2026-0001
        """
        year = bl_date.year
        
        with ReferenceGenerator._bl_lock:
            # Load current counter
            if year not in ReferenceGenerator._bl_counters:
                counter = ReferenceGenerator._load_counters_from_db(session, "BL", year)
                ReferenceGenerator._bl_counters[year] = counter
            
            # Increment counter
            ReferenceGenerator._bl_counters[year] += 1
            counter = ReferenceGenerator._bl_counters[year]
            
            # Save to DB for persistence
            ReferenceGenerator._save_counter_to_db(session, "BL", year, counter)
        
        # Format: BL-2025-0001
        return f"BL-{year}-{counter:04d}"
    
    @staticmethod
    def generate_bidon_ids(session: Session, count: int, reference_date: datetime = None) -> list:
        """
        Generate sequential Bidon IDs: BID-YYYY-MM-XXXX
        
        Args:
            session: SQLAlchemy session
            count: Number of bidon IDs to generate
            reference_date: Date to extract YYYY-MM from (default: today)
        
        Returns:
            list: Bidon IDs like ["BID-2025-12-0001", "BID-2025-12-0002", ...]
        
        Example:
            First call (3 bidons):  ["BID-2025-12-0001", "BID-2025-12-0002", "BID-2025-12-0003"]
            Second call (2 bidons): ["BID-2025-12-0004", "BID-2025-12-0005"]
            Next month:             ["BID-2026-01-0001", "BID-2026-01-0002"]
        """
        if reference_date is None:
            reference_date = datetime.now()
        
        year_month = f"{reference_date.year}-{reference_date.month:02d}"
        bidon_ids = []
        
        with ReferenceGenerator._bidon_lock:
            # Load current counter for this month
            if year_month not in ReferenceGenerator._bidon_counters:
                counter = ReferenceGenerator._load_counters_from_db(session, "BIDON", int(year_month.replace("-", "")))
                ReferenceGenerator._bidon_counters[year_month] = counter
            
            # Generate IDs
            for i in range(count):
                ReferenceGenerator._bidon_counters[year_month] += 1
                counter = ReferenceGenerator._bidon_counters[year_month]
                bidon_id = f"BID-{year_month}-{counter:04d}"
                bidon_ids.append(bidon_id)
            
            # Save to DB
            ReferenceGenerator._save_counter_to_db(
                session, 
                "BIDON", 
                int(year_month.replace("-", "")), 
                ReferenceGenerator._bidon_counters[year_month]
            )
        
        return bidon_ids
    
    @staticmethod
    def reset_counters():
        """Reset in-memory counters (for testing)"""
        with ReferenceGenerator._bc_lock:
            ReferenceGenerator._bc_counters.clear()
        with ReferenceGenerator._bl_lock:
            ReferenceGenerator._bl_counters.clear()
        with ReferenceGenerator._bidon_lock:
            ReferenceGenerator._bidon_counters.clear()
