"""
Application Configuration
Settings, constants, environment variables
"""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings from environment variables"""
    
    # App
    APP_NAME: str = "PIQ WMS V2"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False
    
    # Database
    DATABASE_URL: str = "sqlite:///./wms_database.db"
    
    # API
    API_V1_STR: str = "/api/v1"
    
    # Weighing
    DEFAULT_TOLERANCE_PERCENT: float = 2.5
    MIN_COMMENT_LENGTH: int = 20
    
    # Date tolerances (days)
    DATE_TOLERANCE_EARLY_DAYS: int = 3
    DATE_TOLERANCE_LATE_DAYS: int = 1
    
    # Sensor thresholds
    TEMP_MIN_CELSIUS: float = 18.0
    TEMP_MAX_CELSIUS: float = 23.0
    HUMIDITY_MIN_PERCENT: float = 45.0
    HUMIDITY_MAX_PERCENT: float = 55.0
    LUMINOSITY_MIN_LUX: float = 300.0
    LUMINOSITY_MAX_LUX: float = 700.0
    
    # Simulated sensor values (all zones should be similar)
    SENSOR_TEMP_BASELINE: float = 20.5
    SENSOR_HUMIDITY_BASELINE: float = 50.0
    SENSOR_LUMINOSITY_BASELINE: float = 500.0
    SENSOR_VARIANCE: float = 2.0  # ±2 from baseline
    
    # Zones configuration
    TOTAL_ZONES: int = 6
    ZONE_CAPACITY: int = 100
    BIDON_WEIGHT_KG: float = 30.0
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # .env contient aussi des variables lues ailleurs


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance
    Use this throughout the app to access settings
    """
    return Settings()