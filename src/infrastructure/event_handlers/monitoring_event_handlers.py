"""
Monitoring Event Handlers

When monitoring events are published, these handlers react automatically.
This is the pub/sub pattern - decoupling event producers from consumers.

Example Flow:
1. DetectAnomaliesUseCase publishes AnomalyDetectedEvent
2. Event Bus finds all handlers subscribed to AnomalyDetectedEvent
3. Handlers execute (async/sync):
   - Log anomaly
   - Update dashboard
   - Send notifications
   - Create maintenance tasks

Handlers should be:
- FAST (< 100ms)
- IDEMPOTENT (safe to run twice)
- NOT throw exceptions (catch and log)
"""

import logging
from typing import Optional
from datetime import datetime

from src.domain.events.all_events import (
    SensorDataSimulatedEvent,
    AnomalyDetectedEvent,
    RelocationConfirmedEvent,
)

logger = logging.getLogger(__name__)


# ============================================================================
# SENSOR DATA SIMULATED
# ============================================================================

def on_sensor_data_simulated(event: SensorDataSimulatedEvent) -> None:
    """
    When sensor data is simulated
    
    ACTIONS:
    1. Log the reading
    2. Add to time-series for dashboard graph
    3. Store in sensor_readings table (for history)
    4. Trigger anomaly detection next
    
    Note: Actual anomaly detection is triggered via separate endpoint
    or can be called directly from here if you want auto-detection
    """
    try:
        logger.info(
            f"[SENSOR] Zone {event.zone_id}: "
            f"T={event.temperature}°C, H={event.humidity}%, "
            f"L={event.luminosity} lux"
        )
        
        # In real system, you might:
        # - Store in time-series database (InfluxDB, Prometheus)
        # - Update Redis cache for real-time dashboard
        # - Queue for batch analytics
        
        # For now, just log
        
    except Exception as e:
        logger.error(f"Error handling SensorDataSimulatedEvent: {str(e)}")


# ============================================================================
# ANOMALY DETECTED
# ============================================================================

def on_anomaly_detected_critical(event: AnomalyDetectedEvent) -> None:
    """
    When CRITICAL anomaly detected (e.g., temperature out of range)
    
    ACTIONS:
    1. LOG IMMEDIATELY (critical)
    2. Send URGENT notification to supervisor
    3. Flash alert on dashboard
    4. Suggest relocation to nearby zone
    5. Auto-escalate if not resolved in 30 min
    """
    try:
        if event.severity.upper() == "CRITICAL":
            logger.critical(
                f"[CRITICAL ALERT] Zone {event.zone_id}: "
                f"{event.anomaly_type} = {event.sensor_value} "
                f"(Alert ID: {event.alert_id})"
            )
            
            # Simulate critical alert
            
            # In real system:
            # - Send SMS to supervisor
            # - Create Jira ticket
            # - Call emergency contact
            # - Disable zone from receiving new bidons
        
    except Exception as e:
        logger.error(f"Error handling CRITICAL anomaly: {str(e)}")


def on_anomaly_detected_high(event: AnomalyDetectedEvent) -> None:
    """
    When HIGH anomaly detected (one parameter slightly off)
    
    ACTIONS:
    1. Log with warning level
    2. Send notification to supervisor
    3. Add to dashboard alerts list
    4. Monitor for repeat occurrences
    """
    try:
        if event.severity.upper() == "HIGH":
            logger.warning(
                f"[HIGH ALERT] Zone {event.zone_id}: "
                f"{event.anomaly_type} = {event.sensor_value}"
            )
            
            
            # In real system:
            # - Add to alert dashboard
            # - Notify via email
            # - Start monitoring frequency
        
    except Exception as e:
        logger.error(f"Error handling HIGH anomaly: {str(e)}")


def on_anomaly_detected_medium(event: AnomalyDetectedEvent) -> None:
    """
    When MEDIUM anomaly detected (approaching limit)
    
    ACTIONS:
    1. Log
    2. Record in database for trend analysis
    3. Show on dashboard (non-urgent)
    """
    try:
        if event.severity.upper() == "MEDIUM":
            logger.info(
                f"[MEDIUM] Zone {event.zone_id}: "
                f"{event.anomaly_type} = {event.sensor_value}"
            )
            # Mostly informational
    
    except Exception as e:
        logger.error(f"Error handling MEDIUM anomaly: {str(e)}")


# ============================================================================
# RELOCATION CONFIRMED
# ============================================================================

def on_relocation_confirmed(event: RelocationConfirmedEvent) -> None:
    """
    When operator confirms relocation of bidons
    
    ACTIONS:
    1. Log the relocation
    2. Update zone displays (occupancy)
    3. Mark alert as RESOLVED
    4. Record in audit trail
    5. Calculate new statistics
    6. Update all dashboards via WebSocket
    """
    try:
        logger.info(
            f"[RELOCATION] {event.bidons_relocated} bidons moved: "
            f"{event.zone_id_from} → {event.zone_id_to} "
            f"(Alert: {event.alert_id}, Operator: {event.operator_id})"
        )
        
        
        # In real system:
        # - Update zone occupancy in cache (Redis)
        # - Send WebSocket update to dashboard:
        #   {zone_from: {occupancy: X}, zone_to: {occupancy: Y}}
        # - Close alert notification on frontend
        # - Add entry to bidon_history for audit trail
        # - Trigger warehouse statistics recalculation
        # - Notify operator of success
        
    except Exception as e:
        logger.error(f"Error handling RelocationConfirmedEvent: {str(e)}")


# ============================================================================
# MANUAL REGISTRATION FUNCTION
# ============================================================================

def register_monitoring_handlers(event_bus) -> None:
    """
    Register all monitoring event handlers with event bus
    
    Called on application startup from handlers_registry.py
    
    Usage:
        from src.infrastructure.event_handlers.monitoring_event_handlers import register_monitoring_handlers
        from src.presentation.api.dependencies import get_event_bus
        
        event_bus = get_event_bus()
        register_monitoring_handlers(event_bus)
    """
    try:
        # Subscribe to sensor readings
        event_bus.subscribe(SensorDataSimulatedEvent, on_sensor_data_simulated)
        logger.info("[HANDLERS] Registered: on_sensor_data_simulated")
        
        # Subscribe to anomalies (different severity levels)
        event_bus.subscribe(AnomalyDetectedEvent, on_anomaly_detected_critical)
        event_bus.subscribe(AnomalyDetectedEvent, on_anomaly_detected_high)
        event_bus.subscribe(AnomalyDetectedEvent, on_anomaly_detected_medium)
        logger.info("[HANDLERS] Registered: anomaly handlers (3 severity levels)")
        
        # Subscribe to relocations
        event_bus.subscribe(RelocationConfirmedEvent, on_relocation_confirmed)
        logger.info("[HANDLERS] Registered: on_relocation_confirmed")
        
        logger.info("[HANDLERS] ✅ All monitoring handlers registered!")
        
    except Exception as e:
        logger.error(f"Failed to register monitoring handlers: {str(e)}")
        raise
