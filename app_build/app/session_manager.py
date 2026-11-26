"""In-memory conversation session context manager with TTL eviction."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class SessionContext:
    """Tracks recent conversational context for multi-turn follow-up queries."""

    session_id: str
    last_product_id: Optional[str] = None
    last_product_ids: List[str] = field(default_factory=list)
    last_category: Optional[str] = None
    last_intent: Optional[str] = None
    updated_at: float = field(default_factory=time.time)


class SessionManager:
    """Thread-safe manager for per-session conversational state."""

    def __init__(self, ttl_seconds: int = 3600, max_sessions: int = 1000) -> None:
        self._ttl_seconds = ttl_seconds
        self._max_sessions = max_sessions
        self._sessions: Dict[str, SessionContext] = {}
        self._lock = threading.RLock()

    def _evict_expired(self, now: float) -> None:
        expired = [
            sid
            for sid, ctx in self._sessions.items()
            if (now - ctx.updated_at) > self._ttl_seconds
        ]
        for sid in expired:
            del self._sessions[sid]

        if len(self._sessions) > self._max_sessions:
            ordered = sorted(self._sessions.items(), key=lambda item: item[1].updated_at)
            overflow = len(self._sessions) - self._max_sessions
            for sid, _ in ordered[:overflow]:
                del self._sessions[sid]

    def get(self, session_id: str) -> SessionContext:
        """Retrieve existing session context or create a fresh one."""
        now = time.time()
        with self._lock:
            self._evict_expired(now)
            ctx = self._sessions.get(session_id)
            if ctx is None:
                ctx = SessionContext(session_id=session_id, updated_at=now)
                self._sessions[session_id] = ctx
            return ctx

    def update(
        self,
        session_id: str,
        *,
        last_product_id: Optional[str] = None,
        last_product_ids: Optional[List[str]] = None,
        last_category: Optional[str] = None,
        last_intent: Optional[str] = None,
        clear_product: bool = False,
    ) -> SessionContext:
        """Update session context after handling a turn."""
        now = time.time()
        with self._lock:
            ctx = self.get(session_id)
            if clear_product:
                ctx.last_product_id = None
                ctx.last_product_ids = []
            if last_product_id is not None:
                ctx.last_product_id = last_product_id
            if last_product_ids is not None:
                ctx.last_product_ids = list(last_product_ids)
            if last_category is not None:
                ctx.last_category = last_category
            if last_intent is not None:
                ctx.last_intent = last_intent
            ctx.updated_at = now
            return ctx

    def clear(self, session_id: str) -> None:
        """Delete a session's stored context."""
        with self._lock:
            self._sessions.pop(session_id, None)
