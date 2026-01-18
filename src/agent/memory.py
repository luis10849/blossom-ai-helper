"""Conversation memory management for the agent."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional
from datetime import datetime, timedelta

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage


class ConversationMemory:
    """Simple in-memory conversation store.

    For production, replace with Redis or a database.
    """

    def __init__(self, max_messages: int = 10, ttl_minutes: int = 30):
        self._store: Dict[str, List[BaseMessage]] = defaultdict(list)
        self._timestamps: Dict[str, datetime] = {}
        self.max_messages = max_messages
        self.ttl_minutes = ttl_minutes

    def add_message(self, session_id: str, message: BaseMessage) -> None:
        """Add a message to the conversation history."""
        self._cleanup_expired()

        self._store[session_id].append(message)
        self._timestamps[session_id] = datetime.now()

        # Keep only last N messages
        if len(self._store[session_id]) > self.max_messages:
            self._store[session_id] = self._store[session_id][-self.max_messages:]

    def get_history(self, session_id: str) -> List[BaseMessage]:
        """Get conversation history for a session."""
        self._cleanup_expired()
        return self._store.get(session_id, [])

    def add_exchange(self, session_id: str, user_msg: str, ai_msg: str) -> None:
        """Add a user-AI exchange to history."""
        self.add_message(session_id, HumanMessage(content=user_msg))
        self.add_message(session_id, AIMessage(content=ai_msg))

    def clear(self, session_id: str) -> None:
        """Clear history for a session."""
        self._store.pop(session_id, None)
        self._timestamps.pop(session_id, None)

    def _cleanup_expired(self) -> None:
        """Remove expired sessions."""
        cutoff = datetime.now() - timedelta(minutes=self.ttl_minutes)
        expired = [
            sid for sid, ts in self._timestamps.items()
            if ts < cutoff
        ]
        for sid in expired:
            self._store.pop(sid, None)
            self._timestamps.pop(sid, None)


# Singleton instance
_memory = ConversationMemory()


def get_memory() -> ConversationMemory:
    """Get the conversation memory instance."""
    return _memory
