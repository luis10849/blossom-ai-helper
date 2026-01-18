"""Caching utilities for improved latency."""

from __future__ import annotations

import hashlib
import logging
import time
from functools import wraps
from typing import Any, Callable, Dict, Optional

from src.config import get_settings

logger = logging.getLogger(__name__)


class LRUCache:
    """Simple LRU cache with TTL support."""

    def __init__(self, max_size: int = 100, ttl_seconds: int = 3600):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache: Dict[str, tuple[Any, float]] = {}
        self.access_order: list[str] = []

    def _generate_key(self, *args: Any, **kwargs: Any) -> str:
        """Generate a cache key from arguments."""
        key_data = str(args) + str(sorted(kwargs.items()))
        return hashlib.md5(key_data.encode()).hexdigest()

    def get(self, key: str) -> Optional[Any]:
        """Get a value from cache if it exists and hasn't expired."""
        if key not in self.cache:
            return None

        value, timestamp = self.cache[key]
        if time.time() - timestamp > self.ttl_seconds:
            # Expired
            del self.cache[key]
            if key in self.access_order:
                self.access_order.remove(key)
            return None

        # Update access order
        if key in self.access_order:
            self.access_order.remove(key)
        self.access_order.append(key)

        return value

    def set(self, key: str, value: Any) -> None:
        """Set a value in the cache."""
        # Evict if at capacity
        while len(self.cache) >= self.max_size and self.access_order:
            oldest_key = self.access_order.pop(0)
            if oldest_key in self.cache:
                del self.cache[oldest_key]

        self.cache[key] = (value, time.time())
        self.access_order.append(key)

    def clear(self) -> None:
        """Clear the cache."""
        self.cache.clear()
        self.access_order.clear()

    @property
    def size(self) -> int:
        """Get current cache size."""
        return len(self.cache)


# Global cache instances
_intent_cache: Optional[LRUCache] = None
_response_cache: Optional[LRUCache] = None
_embedding_cache: Optional[LRUCache] = None


def get_intent_cache() -> LRUCache:
    """Get or create the intent classification cache."""
    global _intent_cache
    if _intent_cache is None:
        settings = get_settings()
        _intent_cache = LRUCache(
            max_size=settings.cache_max_size,
            ttl_seconds=settings.cache_ttl_seconds,
        )
    return _intent_cache


def get_response_cache() -> LRUCache:
    """Get or create the response cache."""
    global _response_cache
    if _response_cache is None:
        settings = get_settings()
        _response_cache = LRUCache(
            max_size=settings.cache_max_size,
            ttl_seconds=settings.cache_ttl_seconds,
        )
    return _response_cache


def get_embedding_cache() -> LRUCache:
    """Get or create the embedding cache."""
    global _embedding_cache
    if _embedding_cache is None:
        settings = get_settings()
        _embedding_cache = LRUCache(
            max_size=settings.cache_max_size * 2,  # More embeddings
            ttl_seconds=settings.cache_ttl_seconds * 2,  # Longer TTL for embeddings
        )
    return _embedding_cache


def cached_intent(func: Callable) -> Callable:
    """Decorator to cache intent classification results."""

    @wraps(func)
    async def wrapper(state: dict, *args: Any, **kwargs: Any) -> dict:
        settings = get_settings()
        if not settings.cache_enabled:
            return await func(state, *args, **kwargs)

        cache = get_intent_cache()
        user_query = state.get("user_query", "")
        conversation_history = state.get("conversation_history", [])

        # Include conversation context in cache key for follow-up questions
        history_key = ""
        if conversation_history:
            # Use last message content as part of key
            history_key = conversation_history[-1].content[:100] if conversation_history else ""

        cache_key = cache._generate_key(user_query, history_key)

        cached_result = cache.get(cache_key)
        if cached_result is not None:
            logger.debug(f"Intent cache hit for: {user_query[:30]}...")
            return cached_result

        result = await func(state, *args, **kwargs)
        cache.set(cache_key, result)
        logger.debug(f"Intent cached for: {user_query[:30]}...")
        return result

    return wrapper


def cached_response(func: Callable) -> Callable:
    """Decorator to cache full response results."""

    @wraps(func)
    async def wrapper(state: dict, *args: Any, **kwargs: Any) -> dict:
        settings = get_settings()
        if not settings.cache_enabled:
            return await func(state, *args, **kwargs)

        cache = get_response_cache()
        # Include query, intent, and conversation context in cache key
        user_query = state.get("user_query", "")
        intent = state.get("intent", "")
        conversation_history = state.get("conversation_history", [])

        # Include last message for context-aware caching
        history_key = ""
        if conversation_history:
            history_key = conversation_history[-1].content[:100] if conversation_history else ""

        cache_key = cache._generate_key(user_query, intent, history_key)

        cached_result = cache.get(cache_key)
        if cached_result is not None:
            logger.info(f"Response cache hit for: {user_query[:30]}...")
            return cached_result

        result = await func(state, *args, **kwargs)

        # Only cache successful responses
        if "error" not in result:
            cache.set(cache_key, result)
            logger.debug(f"Response cached for: {user_query[:30]}...")

        return result

    return wrapper


def get_cache_stats() -> dict:
    """Get statistics about cache usage."""
    return {
        "intent_cache_size": get_intent_cache().size,
        "response_cache_size": get_response_cache().size,
        "embedding_cache_size": get_embedding_cache().size,
    }
