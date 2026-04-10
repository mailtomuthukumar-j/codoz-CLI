"""
Event Bus — Inter-agent pub/sub messaging system.

Provides a centralized event system for agents to communicate
without tight coupling. Agents emit events; other agents subscribe
to event types they care about.
"""

import asyncio
from typing import Callable, Any
from collections import defaultdict
import threading


# Standard event type constants
JOB_STARTED = "job:started"
JOB_COMPLETED = "job:completed"
JOB_FAILED = "job:failed"

AGENT_STARTED = "agent:started"
AGENT_COMPLETED = "agent:completed"
AGENT_FAILED = "agent:failed"

SOURCE_DISCOVERED = "source:discovered"
SCRAPE_COMPLETED = "scrape:completed"
CLEANING_COMPLETED = "cleaning:completed"

CLASSIFICATION_COMPLETED = "classification:completed"
VALIDATION_COMPLETED = "validation:completed"

QUALITY_WARNING = "quality:warning"
RETRY_TRIGGERED = "retry:triggered"


class EventBus:
    """
    Pub/sub event bus for inter-agent communication.
    
    Supports both synchronous and asynchronous event handling.
    Thread-safe for multi-threaded execution.
    """

    def __init__(self):
        """Initialize an empty event bus with no subscribers."""
        self._subscribers: dict[str, list[Callable]] = defaultdict(list)
        self._lock = threading.Lock()
        self._event_history: list[dict] = []
        self._max_history = 1000

    def subscribe(self, event_type: str, handler: Callable) -> None:
        """
        Subscribe a handler to an event type.
        
        Args:
            event_type: The type of event to subscribe to
            handler: Callable that receives (event_type, payload) when event fires
        """
        with self._lock:
            self._subscribers[event_type].append(handler)

    def unsubscribe(self, event_type: str, handler: Callable) -> None:
        """
        Unsubscribe a handler from an event type.
        
        Args:
            event_type: The type of event to unsubscribe from
            handler: The handler to remove
        """
        with self._lock:
            if handler in self._subscribers[event_type]:
                self._subscribers[event_type].remove(handler)

    def emit(self, event_type: str, payload: dict) -> None:
        """
        Emit an event synchronously to all subscribers.
        
        Args:
            event_type: The type of event being emitted
            payload: Dictionary of event data
        """
        event_record = {
            "type": event_type,
            "payload": payload
        }
        
        self._add_to_history(event_record)
        
        with self._lock:
            subscribers = list(self._subscribers.get(event_type, []))
        
        for handler in subscribers:
            try:
                handler(event_type, payload)
            except Exception as e:
                print(f"[EventBus] Handler error for {event_type}: {e}")

    def emit_async(self, event_type: str, payload: dict) -> None:
        """
        Emit an event asynchronously (non-blocking).
        
        Creates a background thread to handle the event emission
        so the caller is not blocked.
        
        Args:
            event_type: The type of event being emitted
            payload: Dictionary of event data
        """
        thread = threading.Thread(
            target=self.emit,
            args=(event_type, payload),
            daemon=True
        )
        thread.start()

    def _add_to_history(self, event_record: dict) -> None:
        """Add event to history, maintaining max size."""
        with self._lock:
            self._event_history.append(event_record)
            if len(self._event_history) > self._max_history:
                self._event_history = self._event_history[-self._max_history:]

    def get_history(self, event_type: str = None, limit: int = 100) -> list[dict]:
        """
        Get recent event history.
        
        Args:
            event_type: Optional filter by event type
            limit: Maximum number of events to return
            
        Returns:
            List of event records
        """
        with self._lock:
            history = list(self._event_history)
        
        if event_type:
            history = [e for e in history if e["type"] == event_type]
        
        return history[-limit:]

    def clear_history(self) -> None:
        """Clear all event history."""
        with self._lock:
            self._event_history.clear()

    def get_subscriber_count(self, event_type: str) -> int:
        """Get the number of subscribers for an event type."""
        with self._lock:
            return len(self._subscribers.get(event_type, []))


_global_event_bus = None


def get_event_bus() -> EventBus:
    """Get the global event bus instance (singleton)."""
    global _global_event_bus
    if _global_event_bus is None:
        _global_event_bus = EventBus()
    return _global_event_bus
