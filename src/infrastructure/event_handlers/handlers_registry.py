"""
Event Handlers Registry

Central place to register ALL event handlers on application startup.

Pattern:
1. Application starts (FastAPI startup)
2. handlers_registry.initialize_handlers() is called
3. All domain events get their handlers subscribed
4. Event bus now knows what to do when events are published

This DECOUPLES event producers from consumers:
- Use cases don't know about handlers
- Handlers don't know about use cases
- Everything communicates through event bus

Usage in main.py:
    from src.infrastructure.event_handlers.handlers_registry import initialize_handlers
    from src.presentation.api.dependencies import get_event_bus
    
    @app.on_event("startup")
    def startup_event():
        event_bus = get_event_bus()
        initialize_handlers(event_bus)
"""

import logging

logger = logging.getLogger(__name__)


def initialize_handlers(event_bus) -> None:
    """
    Register all event handlers on application startup.
    
    This ensures that when domain events are published,
    the system knows how to react.
    
    Args:
        event_bus: EventBus singleton instance
    """
    logger.info("[STARTUP] Initializing event handlers...")
    
    try:
        # Import and register monitoring handlers
        from src.infrastructure.event_handlers.monitoring_event_handlers import register_monitoring_handlers
        register_monitoring_handlers(event_bus)
        
        # Future: Import and register other handlers
        # from src.infrastructure.event_handlers.placement_event_handlers import register_placement_handlers
        # register_placement_handlers(event_bus)
        
        # from src.infrastructure.event_handlers.weighing_event_handlers import register_weighing_handlers
        # register_weighing_handlers(event_bus)
        
        logger.info("[STARTUP] ✅ All event handlers initialized!")
        
    except Exception as e:
        logger.error(f"[STARTUP] Failed to initialize handlers: {str(e)}")
        raise


def get_event_handler_status(event_bus) -> dict:
    """
    Debug function: Check what handlers are registered
    
    Returns dict showing all subscribed event handlers
    """
    status = {}
    for event_type, handlers in event_bus._subscribers.items():
        status[event_type.__name__] = {
            "handler_count": len(handlers),
            "handlers": [h.__name__ for h in handlers]
        }
    return status
