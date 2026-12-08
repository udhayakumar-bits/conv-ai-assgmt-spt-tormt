"""In-memory state for multi-turn conversations."""
from dataclasses import dataclass, field
@dataclass
class ConversationState:
    current_intent: str | None = None
    entities: dict = field(default_factory=dict)
    last_user_message: str | None = None
    def update(self, intent=None, entities=None, last_user_message=None):
        if intent and intent != "UNKNOWN": self.current_intent = intent
        if entities: self.entities.update(entities)
        if last_user_message is not None: self.last_user_message = last_user_message
    def clear(self):
        self.current_intent, self.last_user_message = None, None
        self.entities.clear()
