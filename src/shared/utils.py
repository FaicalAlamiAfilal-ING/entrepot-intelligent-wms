"""
Shared Utilities and Helpers
"""

import uuid
from datetime import datetime


def generate_uuid() -> str:
    """Generate a UUID string"""
    return str(uuid.uuid4())


def get_current_timestamp() -> datetime:
    """Get current timestamp"""
    return datetime.now()


def generate_id_with_prefix(prefix: str, sequence: int) -> str:
    """Generate ID with prefix and sequence number
    
    Example: "BC-2025-00001"
    """
    year = datetime.now().year
    return f"{prefix}-{year}-{sequence:05d}"
