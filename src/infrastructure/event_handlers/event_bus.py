"""
Event Bus - Domain Event Publisher/Subscriber

Implements a simple in-memory pub/sub system for domain events.
Allows decoupling between use cases and event handlers.

Usage:
    from src.infrastructure.event_handlers.event_bus import EventBus
    
    # In use case:
    event_bus = EventBus()  # or get from dependencies
    event = BidonWeighedEvent(bidon_id="B1", weight_kg=30.2)
    event_bus.publish(event)
    
    # Handler gets called automatically:
    def on_bidon_weighed(event: BidonWeighedEvent):
        print(f"Bidon {event.bidon_id} weighed: {event.weight_kg}kg")
    
    # Subscribe in startup:
    event_bus.subscribe(BidonWeighedEvent, on_bidon_weighed)
"""

from typing import Dict, List, Callable, Type, Any
from collections import deque
from dataclasses import dataclass
from datetime import datetime


@dataclass
class DomainEvent:
    """Base class for all domain events"""
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class EventBus:
    """
    In-memory pub/sub event bus for domain events
    
    Singleton pattern - one instance per application
    """
    
    def __init__(self):
        """Initialize event bus"""
        # Map from event type to list of handler functions
        self._subscribers: Dict[Type[DomainEvent], List[Callable]] = {}
        # PERF-02 FIX: Use a fixed-size ring buffer instead of an unbounded list.
        # An ever-growing List[DomainEvent] leaks memory for the lifetime of the
        # process — every bidon scan, weigh, place, and exit appends forever.
        # deque(maxlen=1000) automatically discards the oldest entry once the
        # buffer is full, keeping memory flat regardless of uptime.
        self._event_history: deque = deque(maxlen=1000)
    
    def subscribe(self, event_type: Type[DomainEvent], handler: Callable) -> None:
        """
        Subscribe handler to event type
        
        Args:
            event_type: Event class to listen for (e.g., BidonWeighedEvent)
            handler: Callable that receives the event
            
        Example:
            event_bus.subscribe(BidonWeighedEvent, on_bidon_weighed)
        """
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        
        self._subscribers[event_type].append(handler)
    
    def unsubscribe(self, event_type: Type[DomainEvent], handler: Callable) -> None:
        """
        Unsubscribe handler from event type
        
        Args:
            event_type: Event class
            handler: Handler to remove
        """
        if event_type in self._subscribers:
            if handler in self._subscribers[event_type]:
                self._subscribers[event_type].remove(handler)
    
    def publish(self, event: DomainEvent) -> None:
        """
        Publish event to all subscribed handlers
        
        Handlers are called synchronously in the order they were subscribed.
        If a handler raises an exception, it's logged but doesn't stop other handlers.
        
        Args:
            event: Event instance to publish
            
        Example:
            event = BidonWeighedEvent(bidon_id="B1", weight_kg=30.2)
            event_bus.publish(event)
        """
        # Store in history
        self._event_history.append(event)
        
        # Find handlers for this event type
        event_type = type(event)
        handlers = self._subscribers.get(event_type, [])
        
        # Call each handler
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                # Log but don't fail - handlers should be independent
                print(f"Error in event handler {handler.__name__}: {str(e)}")
    
    def clear_subscribers(self) -> None:
        """
        Clear all subscribers
        
        Useful for testing - reset to clean slate
        """
        self._subscribers.clear()
    
    def clear_history(self) -> None:
        """Clear event history"""
        self._event_history.clear()
    
    def get_history(self) -> List[DomainEvent]:
        """
        Get all published events (for debugging/auditing)
        
        Returns:
            List of events in publish order
        """
        return list(self._event_history)
    
    def get_history_by_type(self, event_type: Type[DomainEvent]) -> List[DomainEvent]:
        """
        Get published events of a specific type
        
        Args:
            event_type: Event class to filter by
            
        Returns:
            List of events of that type
        """
        return [e for e in self._event_history if isinstance(e, event_type)]
    
    def subscriber_count(self, event_type: Type[DomainEvent]) -> int:
        """
        Count handlers subscribed to an event type
        
        Args:
            event_type: Event class
            
        Returns:
            Number of handlers
        """
        return len(self._subscribers.get(event_type, []))
