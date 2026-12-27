"""Multi-turn conversation state manager for Ask Zippto follow-up resolution."""

from typing import Dict, List, Optional


class ConversationManager:
    """Maintains conversation turns and last resolved intent/city for follow-up questions."""

    def __init__(self):
        self.history: List[Dict] = []
        self.last_intent: Optional[str] = None
        self.last_city: Optional[str] = None

    def update(self, question: str, parsed: Dict, answer: str) -> None:
        resolved_city = parsed.get("city")
        if not resolved_city:
            for c in ["Hyderabad", "Gurugram", "Mumbai", "Bengaluru"]:
                if f"**{c}**" in answer:
                    resolved_city = c
                    break
        self.history.append({"question": question, "intent": parsed["intent"], "city": resolved_city, "answer": answer})
        if parsed["intent"] != "unsupported":
            self.last_intent = parsed["intent"]
        if resolved_city:
            self.last_city = resolved_city

    def clear(self) -> None:
        self.history.clear()
        self.last_intent = None
        self.last_city = None
