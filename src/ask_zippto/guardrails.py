"""Guardrails to prevent out-of-scope answers or fabricated metrics."""

from typing import Tuple

OUT_OF_SCOPE_KEYWORDS = [
    "weather", "stock price", "bitcoin", "crypto", "president", "recipe",
    "football", "cricket", "movie", "write a poem", "python code for",
]


def check_question_guardrails(question: str) -> Tuple[bool, str]:
    """Check if question is valid and within Zippto Night Intelligence scope."""
    if not question or len(question.strip()) < 3:
        return False, "Please enter a clear business question about Zippto's night or day delivery performance."

    ql = question.lower()
    for kw in OUT_OF_SCOPE_KEYWORDS:
        if kw in ql:
            return (
                False,
                "I am Ask Zippto, a specialized analytics assistant for Zippto's delivery, unit economics, "
                "experiment, forecast, and NightOps simulation data. I cannot answer general off-topic questions.",
            )
    return True, ""
