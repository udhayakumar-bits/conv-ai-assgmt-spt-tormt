"""
Conversation state management.

Maintains information across multiple messages
during a conversation.
"""


class ConversationState:

    def __init__(self):

        self.current_intent = None

        self.entities = {}

        self.missing_entities = []

        self.conversation_history = []

        self.role = "administrator"

        self.pending_action = None

        self.last_entities = {}

    def update_intent(self, intent):

        self.current_intent = intent

    def update_entities(self, new_entities):

        self.entities.update(new_entities)

    def update_missing_entities(self, missing):

        self.missing_entities = missing

    def add_message(self, role, message):

        self.conversation_history.append({
            "role": role,
            "message": message
        })

    def get_state(self):

        return {
            "intent": self.current_intent,
            "entities": self.entities,
            "missing_entities": self.missing_entities,
            "history": self.conversation_history,
            "role": self.role,
            "pending_action": self.pending_action,
            "last_entities": self.last_entities
        }

    def remember(self, entities):
        """
        Keep the references of a finished request ("that match", "that
        team") for the next one. Also sent to the LLM as context.
        """

        keep = ("match_id", "team", "team_a", "team_b", "pitch", "day")

        self.last_entities = {
            key: entities[key] for key in keep if key in entities
        }

    def clear_request(self):
        """Forget the current request but keep the conversation history."""

        self.current_intent = None
        self.entities = {}
        self.missing_entities = []
        self.pending_action = None

    def reset(self):

        self.current_intent = None
        self.entities = {}
        self.missing_entities = []
        self.conversation_history = []
        self.pending_action = None
        self.last_entities = {}
