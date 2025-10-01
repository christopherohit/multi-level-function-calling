"""
Conversation memory and state management for the customer support agent.
Implements stateful conversations and context persistence.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import json
import uuid
from dataclasses import dataclass, asdict
from langchain.schema import BaseMessage, HumanMessage, AIMessage


@dataclass
class ConversationContext:
    """Context information for a conversation."""
    conversation_id: str
    customer_email: Optional[str] = None
    customer_name: Optional[str] = None
    customer_plan: Optional[str] = None
    issue_category: Optional[str] = None
    urgency_level: str = "normal"  # low, normal, high, urgent
    resolved: bool = False
    last_activity: datetime = None
    tags: List[str] = None

    def __post_init__(self):
        if self.last_activity is None:
            self.last_activity = datetime.now()
        if self.tags is None:
            self.tags = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        data = asdict(self)
        data['last_activity'] = self.last_activity.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationContext':
        """Create from dictionary."""
        data_copy = data.copy()
        data_copy['last_activity'] = datetime.fromisoformat(data['last_activity'])
        return cls(**data_copy)


@dataclass
class ConversationEntry:
    """A single entry in the conversation."""
    message_id: str
    timestamp: datetime
    role: str  # 'human' or 'assistant'
    content: str
    metadata: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage."""
        data = asdict(self)
        data['timestamp'] = self.timestamp.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ConversationEntry':
        """Create from dictionary."""
        data_copy = data.copy()
        data_copy['timestamp'] = datetime.fromisoformat(data['timestamp'])
        return cls(**data_copy)


class ConversationMemory:
    """
    In-memory conversation storage with persistence capabilities.
    In production, this would be backed by Redis, database, or external storage.
    """

    def __init__(self):
        self.conversations: Dict[str, List[ConversationEntry]] = {}
        self.contexts: Dict[str, ConversationContext] = {}
        self.max_history_per_conversation = 50  # Limit to prevent memory issues

    def create_conversation(self, initial_message: str = None) -> str:
        """Create a new conversation and return its ID."""
        conversation_id = str(uuid.uuid4())

        self.conversations[conversation_id] = []
        self.contexts[conversation_id] = ConversationContext(conversation_id=conversation_id)

        if initial_message:
            self.add_message(conversation_id, "human", initial_message)

        return conversation_id

    def add_message(self, conversation_id: str, role: str, content: str,
                   metadata: Optional[Dict[str, Any]] = None) -> str:
        """Add a message to the conversation."""
        if conversation_id not in self.conversations:
            raise ValueError(f"Conversation {conversation_id} not found")

        message_id = str(uuid.uuid4())
        entry = ConversationEntry(
            message_id=message_id,
            timestamp=datetime.now(),
            role=role,
            content=content,
            metadata=metadata
        )

        self.conversations[conversation_id].append(entry)

        # Update context
        if conversation_id in self.contexts:
            self.contexts[conversation_id].last_activity = datetime.now()

        # Trim history if too long
        if len(self.conversations[conversation_id]) > self.max_history_per_conversation:
            self.conversations[conversation_id] = self.conversations[conversation_id][-self.max_history_per_conversation:]

        return message_id

    def get_messages(self, conversation_id: str, limit: Optional[int] = None) -> List[ConversationEntry]:
        """Get messages for a conversation."""
        if conversation_id not in self.conversations:
            return []

        messages = self.conversations[conversation_id]
        if limit:
            messages = messages[-limit:]

        return messages

    def get_langchain_messages(self, conversation_id: str, limit: Optional[int] = None) -> List[BaseMessage]:
        """Get messages in LangChain format for agent memory."""
        entries = self.get_messages(conversation_id, limit)
        messages = []

        for entry in entries:
            if entry.role == "human":
                messages.append(HumanMessage(content=entry.content))
            elif entry.role == "assistant":
                messages.append(AIMessage(content=entry.content))

        return messages

    def update_context(self, conversation_id: str, **updates) -> None:
        """Update conversation context."""
        if conversation_id not in self.contexts:
            return

        context = self.contexts[conversation_id]

        for key, value in updates.items():
            if hasattr(context, key):
                setattr(context, key, value)

        context.last_activity = datetime.now()

    def get_context(self, conversation_id: str) -> Optional[ConversationContext]:
        """Get conversation context."""
        return self.contexts.get(conversation_id)

    def mark_resolved(self, conversation_id: str) -> None:
        """Mark a conversation as resolved."""
        self.update_context(conversation_id, resolved=True)

    def get_active_conversations(self, hours: int = 24) -> List[str]:
        """Get conversations active within the last N hours."""
        cutoff = datetime.now() - timedelta(hours=hours)
        active = []

        for conv_id, context in self.contexts.items():
            if context.last_activity > cutoff and not context.resolved:
                active.append(conv_id)

        return active

    def cleanup_old_conversations(self, days: int = 30) -> int:
        """Remove conversations older than N days. Returns number removed."""
        cutoff = datetime.now() - timedelta(days=days)
        to_remove = []

        for conv_id, context in self.contexts.items():
            if context.last_activity < cutoff:
                to_remove.append(conv_id)

        for conv_id in to_remove:
            del self.conversations[conv_id]
            del self.contexts[conv_id]

        return len(to_remove)

    def save_to_file(self, filepath: str) -> None:
        """Save conversations to file (for persistence)."""
        data = {
            'conversations': {
                conv_id: [entry.to_dict() for entry in entries]
                for conv_id, entries in self.conversations.items()
            },
            'contexts': {
                conv_id: context.to_dict()
                for conv_id, context in self.contexts.items()
            }
        }

        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)

    def load_from_file(self, filepath: str) -> None:
        """Load conversations from file."""
        try:
            with open(filepath, 'r') as f:
                data = json.load(f)

            self.conversations = {
                conv_id: [ConversationEntry.from_dict(entry) for entry in entries]
                for conv_id, entries in data.get('conversations', {}).items()
            }

            self.contexts = {
                conv_id: ConversationContext.from_dict(context)
                for conv_id, context in data.get('contexts', {}).items()
            }

        except FileNotFoundError:
            pass  # File doesn't exist, start fresh


# Global conversation memory instance
conversation_memory = ConversationMemory()


def extract_conversation_context(message: str, existing_context: Optional[ConversationContext] = None) -> Dict[str, Any]:
    """
    Extract contextual information from a message to update conversation context.
    This is a simple rule-based extractor - in production, you might use NLP.
    """
    updates = {}
    message_lower = message.lower()

    # Extract urgency indicators
    if any(word in message_lower for word in ['urgent', 'emergency', 'asap', 'immediately']):
        updates['urgency_level'] = 'urgent'
    elif any(word in message_lower for word in ['soon', 'quickly', 'important']):
        updates['urgency_level'] = 'high'

    # Extract issue categories
    if any(word in message_lower for word in ['billing', 'charge', 'payment', 'invoice', 'cost']):
        updates['issue_category'] = 'billing'
        updates.setdefault('tags', []).append('billing')
    elif any(word in message_lower for word in ['login', 'password', 'account', 'access']):
        updates['issue_category'] = 'account'
        updates.setdefault('tags', []).append('account')
    elif any(word in message_lower for word in ['error', 'bug', 'broken', 'not working', 'crash']):
        updates['issue_category'] = 'technical'
        updates.setdefault('tags', []).append('technical')

    # Check for resolution indicators
    if any(word in message_lower for word in ['thank you', 'that worked', 'problem solved', 'resolved']):
        updates['resolved'] = True

    return updates
