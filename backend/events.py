"""
Domain Event Bus for Service Decoupling.

Phase 13 Week 4: Repository Pattern Architecture

Provides a simple in-memory event bus for domain events.
Enables loose coupling between services without direct dependencies.

Events:
- conversation.created - When a new conversation is created
- conversation.transcription_complete - When transcription finishes
- conversation.title_generated - When AI generates a title
- conversation.summary_generated - When AI generates a summary
- conversation.deleted - When a conversation is deleted
- speaker.merged - When speakers are merged
- speaker.renamed - When a speaker is renamed
- speaker.deleted - When a speaker is deleted
- segment.reassigned - When a segment is reassigned to another speaker
- segment.deleted - When a segment is deleted
- tag.created - When a new tag is created
- tag.assigned - When tags are assigned to a conversation
- tag.removed - When a tag is removed from a conversation

Usage:
    from backend.events import event_bus, DomainEvent

    # Define an event
    class ConversationCreated(DomainEvent):
        pass

    # Subscribe to events
    @event_bus.subscribe("conversation.created")
    def on_conversation_created(event: ConversationCreated):
        print(f"Conversation {event.data['id']} created")

    # Publish events
    event_bus.publish(ConversationCreated(
        event_type="conversation.created",
        data={"id": 123, "title": "Test"}
    ))
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from collections import defaultdict

logger = logging.getLogger(__name__)


@dataclass
class DomainEvent:
    """
    Base class for domain events.

    Attributes:
        event_type: Dot-notation event name (e.g., "conversation.created")
        data: Dictionary of event payload data
        timestamp: When the event occurred (UTC)
        metadata: Optional additional metadata
    """
    event_type: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __repr__(self) -> str:
        return f"<DomainEvent({self.event_type}, data={self.data})>"


# Type alias for event handlers
EventHandler = Callable[[DomainEvent], None]


class EventBus:
    """
    Simple in-memory event bus for domain events.

    Features:
    - Subscribe to events by type
    - Wildcard subscriptions (e.g., "conversation.*")
    - Error handling in handlers (non-blocking)
    - Event logging for debugging

    Thread Safety:
    - Not thread-safe by default
    - Use with caution in multi-threaded contexts
    - For production: Consider using a proper message queue
    """

    def __init__(self):
        """Initialize the event bus with empty subscriber lists."""
        self._handlers: Dict[str, List[EventHandler]] = defaultdict(list)
        self._wildcard_handlers: Dict[str, List[EventHandler]] = defaultdict(list)
        self._log_events: bool = False

    def subscribe(
        self,
        event_type: str
    ) -> Callable[[EventHandler], EventHandler]:
        """
        Decorator to subscribe a handler to an event type.

        Args:
            event_type: Event type to subscribe to. Supports wildcards:
                       - "conversation.created" - Exact match
                       - "conversation.*" - All conversation events
                       - "*" - All events

        Returns:
            Decorator function

        Example:
            @event_bus.subscribe("conversation.created")
            def on_conversation_created(event):
                print(f"Created: {event.data}")
        """
        def decorator(handler: EventHandler) -> EventHandler:
            if event_type.endswith(".*"):
                prefix = event_type[:-2]  # Remove ".*"
                self._wildcard_handlers[prefix].append(handler)
                logger.debug(f"Registered wildcard handler for '{prefix}.*': {handler.__name__}")
            elif event_type == "*":
                self._wildcard_handlers[""].append(handler)
                logger.debug(f"Registered global handler: {handler.__name__}")
            else:
                self._handlers[event_type].append(handler)
                logger.debug(f"Registered handler for '{event_type}': {handler.__name__}")
            return handler
        return decorator

    def add_handler(self, event_type: str, handler: EventHandler) -> None:
        """
        Programmatically add a handler for an event type.

        Args:
            event_type: Event type to handle
            handler: Handler function

        Example:
            event_bus.add_handler("conversation.created", my_handler)
        """
        self.subscribe(event_type)(handler)

    def remove_handler(self, event_type: str, handler: EventHandler) -> bool:
        """
        Remove a handler from an event type.

        Args:
            event_type: Event type
            handler: Handler to remove

        Returns:
            True if handler was removed, False if not found
        """
        if event_type.endswith(".*"):
            prefix = event_type[:-2]
            if handler in self._wildcard_handlers[prefix]:
                self._wildcard_handlers[prefix].remove(handler)
                return True
        elif event_type == "*":
            if handler in self._wildcard_handlers[""]:
                self._wildcard_handlers[""].remove(handler)
                return True
        else:
            if handler in self._handlers[event_type]:
                self._handlers[event_type].remove(handler)
                return True
        return False

    def publish(self, event: DomainEvent) -> int:
        """
        Publish an event to all subscribers.

        Args:
            event: The domain event to publish

        Returns:
            Number of handlers that were called

        Note:
            Handlers are called synchronously in order of registration.
            Errors in handlers are logged but do not stop other handlers.
        """
        handlers_called = 0

        if self._log_events:
            logger.info(f"Publishing event: {event}")

        # Get all matching handlers
        matching_handlers = self._get_matching_handlers(event.event_type)

        for handler in matching_handlers:
            try:
                handler(event)
                handlers_called += 1
            except Exception as e:
                logger.error(
                    f"Error in event handler {handler.__name__} for "
                    f"'{event.event_type}': {e}",
                    exc_info=True
                )

        if self._log_events:
            logger.debug(f"Event '{event.event_type}' handled by {handlers_called} handlers")

        return handlers_called

    def _get_matching_handlers(self, event_type: str) -> List[EventHandler]:
        """
        Get all handlers that match an event type.

        Args:
            event_type: The event type to match

        Returns:
            List of matching handlers
        """
        handlers = []

        # Exact match handlers
        handlers.extend(self._handlers[event_type])

        # Wildcard handlers
        for prefix, prefix_handlers in self._wildcard_handlers.items():
            if prefix == "":  # Global handlers
                handlers.extend(prefix_handlers)
            elif event_type.startswith(prefix + "."):
                handlers.extend(prefix_handlers)

        return handlers

    def clear(self) -> None:
        """Clear all handlers. Useful for testing."""
        self._handlers.clear()
        self._wildcard_handlers.clear()

    def enable_logging(self, enabled: bool = True) -> None:
        """
        Enable or disable event logging.

        Args:
            enabled: Whether to log events
        """
        self._log_events = enabled

    def get_handler_count(self, event_type: Optional[str] = None) -> int:
        """
        Get count of registered handlers.

        Args:
            event_type: Optional event type to count. If None, counts all.

        Returns:
            Number of handlers
        """
        if event_type is None:
            total = sum(len(h) for h in self._handlers.values())
            total += sum(len(h) for h in self._wildcard_handlers.values())
            return total

        count = len(self._handlers.get(event_type, []))
        for prefix, handlers in self._wildcard_handlers.items():
            if prefix == "" or event_type.startswith(prefix + "."):
                count += len(handlers)
        return count


# Global event bus instance
event_bus = EventBus()


# Pre-defined event types as constants
class EventTypes:
    """
    Constants for domain event types.

    Using constants prevents typos and enables autocomplete.
    """
    # Conversation events
    CONVERSATION_CREATED = "conversation.created"
    CONVERSATION_TRANSCRIPTION_COMPLETE = "conversation.transcription_complete"
    CONVERSATION_TITLE_GENERATED = "conversation.title_generated"
    CONVERSATION_SUMMARY_GENERATED = "conversation.summary_generated"
    CONVERSATION_DELETED = "conversation.deleted"

    # Speaker events
    SPEAKER_MERGED = "speaker.merged"
    SPEAKER_RENAMED = "speaker.renamed"
    SPEAKER_DELETED = "speaker.deleted"

    # Segment events
    SEGMENT_REASSIGNED = "segment.reassigned"
    SEGMENT_DELETED = "segment.deleted"

    # Tag events
    TAG_CREATED = "tag.created"
    TAG_UPDATED = "tag.updated"
    TAG_DELETED = "tag.deleted"
    TAG_ASSIGNED = "tag.assigned"
    TAG_REMOVED = "tag.removed"


# Convenience functions for creating events
def create_event(event_type: str, **data) -> DomainEvent:
    """
    Create a domain event with the given type and data.

    Args:
        event_type: Event type (use EventTypes constants)
        **data: Event payload as keyword arguments

    Returns:
        DomainEvent instance

    Example:
        event = create_event(
            EventTypes.CONVERSATION_CREATED,
            id=123,
            title="Test Conversation"
        )
    """
    return DomainEvent(event_type=event_type, data=data)


def publish_event(event_type: str, **data) -> int:
    """
    Convenience function to create and publish an event in one call.

    Args:
        event_type: Event type (use EventTypes constants)
        **data: Event payload as keyword arguments

    Returns:
        Number of handlers called

    Example:
        publish_event(EventTypes.CONVERSATION_CREATED, id=123)
    """
    event = create_event(event_type, **data)
    return event_bus.publish(event)
