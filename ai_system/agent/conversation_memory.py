"""
Conversation Memory System for Semantic Kernel Agent
===================================================

Implements persistent conversation memory to allow the agent to:
- Remember previous analyses
- Build context across multiple queries
- Reference past recommendations
- Track analysis history per stock
"""

import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from dataclasses import dataclass, field, asdict
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class ConversationTurn:
    """Single turn in a conversation."""
    timestamp: str
    stock_symbol: str
    user_query: str
    agent_response: str
    tools_used: List[str] = field(default_factory=list)
    execution_mode: str = "unknown"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class ConversationSession:
    """Complete conversation session with memory."""
    session_id: str
    started_at: str
    last_updated: str
    turns: List[ConversationTurn] = field(default_factory=list)
    context_summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "session_id": self.session_id,
            "started_at": self.started_at,
            "last_updated": self.last_updated,
            "turns": [turn.to_dict() for turn in self.turns],
            "context_summary": self.context_summary,
            "total_turns": len(self.turns)
        }

    def add_turn(self, turn: ConversationTurn):
        """Add a conversation turn."""
        self.turns.append(turn)
        self.last_updated = datetime.now().isoformat()


class ConversationMemory:
    """
    Manages conversation memory for the agent.

    Features:
    - Per-session memory storage
    - Per-stock analysis history
    - Context summarization
    - Memory persistence (optional)
    """

    def __init__(self, persist_path: Optional[str] = None, max_turns_per_session: int = 10):
        """
        Initialize conversation memory.

        Args:
            persist_path: Optional path to persist memory to disk
            max_turns_per_session: Maximum turns to keep in memory
        """
        self.sessions: Dict[str, ConversationSession] = {}
        self.stock_history: Dict[str, List[str]] = {}  # stock_symbol -> session_ids
        self.persist_path = Path(persist_path) if persist_path else None
        self.max_turns_per_session = max_turns_per_session

        if self.persist_path and self.persist_path.exists():
            self._load_from_disk()

        logger.info(f"Conversation memory initialized (persist: {self.persist_path is not None})")

    def create_session(self, session_id: str) -> ConversationSession:
        """
        Create a new conversation session.

        Args:
            session_id: Unique session identifier

        Returns:
            ConversationSession object
        """
        if session_id in self.sessions:
            logger.warning(f"Session {session_id} already exists, returning existing")
            return self.sessions[session_id]

        session = ConversationSession(
            session_id=session_id,
            started_at=datetime.now().isoformat(),
            last_updated=datetime.now().isoformat()
        )

        self.sessions[session_id] = session
        logger.info(f"Created conversation session: {session_id}")

        return session

    def add_interaction(
        self,
        session_id: str,
        stock_symbol: str,
        user_query: str,
        agent_response: str,
        tools_used: List[str] = None,
        execution_mode: str = "unknown"
    ):
        """
        Add an interaction to the conversation memory.

        Args:
            session_id: Session identifier
            stock_symbol: Stock being analyzed
            user_query: User's query
            agent_response: Agent's response
            tools_used: List of tools the agent used
            execution_mode: Execution mode (rag_only, semantic_kernel_iterative)
        """
        # Get or create session
        if session_id not in self.sessions:
            self.create_session(session_id)

        session = self.sessions[session_id]

        # Create conversation turn
        turn = ConversationTurn(
            timestamp=datetime.now().isoformat(),
            stock_symbol=stock_symbol,
            user_query=user_query,
            agent_response=agent_response,
            tools_used=tools_used or [],
            execution_mode=execution_mode
        )

        # Add to session
        session.add_turn(turn)

        # Track stock history
        if stock_symbol not in self.stock_history:
            self.stock_history[stock_symbol] = []
        if session_id not in self.stock_history[stock_symbol]:
            self.stock_history[stock_symbol].append(session_id)

        # Prune if too many turns
        if len(session.turns) > self.max_turns_per_session:
            session.turns = session.turns[-self.max_turns_per_session:]
            logger.info(f"Pruned session {session_id} to {self.max_turns_per_session} turns")

        # Persist if enabled
        if self.persist_path:
            self._save_to_disk()

        logger.info(f"Added interaction to session {session_id} (total turns: {len(session.turns)})")

    def get_session_context(self, session_id: str, include_last_n: int = 3) -> str:
        """
        Get conversation context for a session.

        Args:
            session_id: Session identifier
            include_last_n: Number of recent turns to include

        Returns:
            Formatted context string
        """
        if session_id not in self.sessions:
            return ""

        session = self.sessions[session_id]

        if not session.turns:
            return ""

        # Get last N turns
        recent_turns = session.turns[-include_last_n:]

        context_parts = ["## Previous Conversation Context:\n"]

        for i, turn in enumerate(recent_turns, 1):
            context_parts.append(f"\n**Turn {i}** ({turn.timestamp[:19]}):")
            context_parts.append(f"Stock: {turn.stock_symbol}")
            context_parts.append(f"Query: {turn.user_query}")
            context_parts.append(f"Response (summary): {turn.agent_response[:200]}...")

            if turn.tools_used:
                context_parts.append(f"Tools Used: {', '.join(turn.tools_used)}")

        context_parts.append("\n---\n")

        return "\n".join(context_parts)

    def get_stock_history(self, stock_symbol: str, max_entries: int = 5) -> List[Dict[str, Any]]:
        """
        Get analysis history for a specific stock.

        Args:
            stock_symbol: Stock symbol
            max_entries: Maximum history entries to return

        Returns:
            List of analysis records
        """
        if stock_symbol not in self.stock_history:
            return []

        history = []

        for session_id in self.stock_history[stock_symbol][-max_entries:]:
            if session_id in self.sessions:
                session = self.sessions[session_id]

                # Find turns for this stock
                stock_turns = [t for t in session.turns if t.stock_symbol == stock_symbol]

                for turn in stock_turns:
                    history.append({
                        "timestamp": turn.timestamp,
                        "query": turn.user_query,
                        "response_preview": turn.agent_response[:150],
                        "execution_mode": turn.execution_mode,
                        "tools_used": turn.tools_used
                    })

        return history[-max_entries:]

    def clear_session(self, session_id: str):
        """Clear a specific session from memory."""
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Cleared session: {session_id}")

            # Update stock history
            for stock_symbol in list(self.stock_history.keys()):
                if session_id in self.stock_history[stock_symbol]:
                    self.stock_history[stock_symbol].remove(session_id)

    def _save_to_disk(self):
        """Persist memory to disk."""
        if not self.persist_path:
            return

        try:
            self.persist_path.parent.mkdir(parents=True, exist_ok=True)

            data = {
                "sessions": {sid: session.to_dict() for sid, session in self.sessions.items()},
                "stock_history": self.stock_history,
                "last_saved": datetime.now().isoformat()
            }

            with open(self.persist_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            logger.debug(f"Memory saved to {self.persist_path}")

        except Exception as e:
            logger.error(f"Failed to save memory to disk: {e}")

    def _load_from_disk(self):
        """Load memory from disk."""
        try:
            with open(self.persist_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Reconstruct sessions
            for session_id, session_data in data.get("sessions", {}).items():
                session = ConversationSession(
                    session_id=session_data["session_id"],
                    started_at=session_data["started_at"],
                    last_updated=session_data["last_updated"],
                    context_summary=session_data.get("context_summary", "")
                )

                # Reconstruct turns
                for turn_data in session_data.get("turns", []):
                    turn = ConversationTurn(
                        timestamp=turn_data["timestamp"],
                        stock_symbol=turn_data["stock_symbol"],
                        user_query=turn_data["user_query"],
                        agent_response=turn_data["agent_response"],
                        tools_used=turn_data.get("tools_used", []),
                        execution_mode=turn_data.get("execution_mode", "unknown")
                    )
                    session.turns.append(turn)

                self.sessions[session_id] = session

            self.stock_history = data.get("stock_history", {})

            logger.info(f"Loaded {len(self.sessions)} sessions from disk")

        except Exception as e:
            logger.error(f"Failed to load memory from disk: {e}")

    def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics."""
        total_turns = sum(len(s.turns) for s in self.sessions.values())

        return {
            "total_sessions": len(self.sessions),
            "total_turns": total_turns,
            "stocks_tracked": len(self.stock_history),
            "avg_turns_per_session": total_turns / len(self.sessions) if self.sessions else 0,
            "persisted": self.persist_path is not None
        }


# Singleton instance
_global_memory: Optional[ConversationMemory] = None


def get_conversation_memory(
    persist_path: Optional[str] = None,
    max_turns: int = 10
) -> ConversationMemory:
    """
    Get or create global conversation memory instance.

    Args:
        persist_path: Optional path for persistence
        max_turns: Max turns per session

    Returns:
        ConversationMemory instance
    """
    global _global_memory

    if _global_memory is None:
        _global_memory = ConversationMemory(
            persist_path=persist_path,
            max_turns_per_session=max_turns
        )

    return _global_memory


# Export
__all__ = [
    'ConversationMemory',
    'ConversationSession',
    'ConversationTurn',
    'get_conversation_memory'
]
