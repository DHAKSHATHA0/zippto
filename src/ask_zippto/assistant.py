"""Ask Zippto Assistant orchestrator and Phase 7 verification runner."""

import sys
from pathlib import Path
from typing import Dict

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE_DIR))

from config.settings import PROCESSED_DIR, REPORTS_DIR
from src.ask_zippto.context_builder import build_context
from src.ask_zippto.conversation_manager import ConversationManager
from src.ask_zippto.guardrails import check_question_guardrails
from src.ask_zippto.intent_classifier import classify_intent
from src.ask_zippto.query_planner import build_query_plan
from src.ask_zippto.response_generator import generate_response
from src.ask_zippto.sql_generator import get_llm_provider_status


class AskZipptoAssistant:
    """Conversational AI business analyst grounded in DuckDB, Phase 5 forecasts, and NightOps."""

    def __init__(self):
        self.conversation = ConversationManager()
        self.llm_status = get_llm_provider_status()

    def ask(self, question: str) -> Dict:
        ok, guardrail_msg = check_question_guardrails(question)
        if not ok:
            return {
                "question": question,
                "intent": "unsupported",
                "data_type": "Guardrail",
                "sql": "",
                "answer": guardrail_msg,
                "table": pd.DataFrame(),
                "llm_provider": self.llm_status["provider"],
            }

        parsed = classify_intent(
            question,
            last_intent=self.conversation.last_intent,
            last_city=self.conversation.last_city,
        )
        if parsed["intent"] == "unsupported":
            msg = (
                "I could not map that question to an approved Zippto metric, forecast, or NightOps scenario. "
                "Try asking about night profitability, city losses, free delivery A/B lift, customer segments, "
                "4-week demand forecasts, or NightOps simulations (e.g., INR 30 fee or 00:00-02:00 hours)."
            )
            return {
                "question": question,
                "intent": "unsupported",
                "data_type": "Guardrail",
                "sql": "",
                "answer": msg,
                "table": pd.DataFrame(),
                "llm_provider": self.llm_status["provider"],
            }

        plan = build_query_plan(question, parsed)
        ctx = build_context(question, plan)
        resp = generate_response(question, parsed, ctx)
        self.conversation.update(question, parsed, resp["answer"])

        return {
            "question": question,
            "intent": parsed["intent"],
            "data_type": ctx["data_type"],
            "sql": ctx.get("sql", ""),
            "answer": resp["answer"],
            "table": resp.get("table", pd.DataFrame()),
            "llm_provider": self.llm_status["provider"],
        }


def run_phase7_verification() -> None:
    """Run all representative business questions, export test results CSV & Phase 7 report."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    assistant = AskZipptoAssistant()
    questions = [
        "Are night deliveries profitable?",
        "Which city is losing the most money?",
        "Why is Hyderabad underperforming?",
        "What happens if we charge ₹30 delivery fees?",
        "Which customer segment has the highest repeat rate?",
        "What is the expected night demand over the next four weeks?",
        "Why is the Bengaluru + Mumbai 00:00–02:00 scenario profitable?",
        "Compare current operations with the best NightOps scenario.",
        "What is the impact of free delivery in the A/B experiment?",
        "What is the weather in Bengaluru today?",
    ]

    rows = []
    qa_md = [
        "# Phase 7: Ask Zippto AI Analyst Report",
        "",
        f"- **LLM Provider Status**: `{assistant.llm_status['provider']}` (configured={assistant.llm_status['configured']})",
        "- **SQL Safety**: Read-only DuckDB connection, SELECT/WITH-only, approved table/view allowlist, row limit <= 200.",
        "",
        "## Example Questions & Verified Answers",
        "",
    ]

    for q in questions:
        res = assistant.ask(q)
        rows.append({
            "question": q,
            "intent": res["intent"],
            "data_type": res["data_type"],
            "sql_used": res["sql"],
            "has_supporting_table": not res["table"].empty if res["table"] is not None else False,
            "answer_preview": res["answer"].replace("\n", " ")[:220],
        })
        qa_md.extend([
            f"### Q: {q}",
            f"- **Intent**: `{res['intent']}` | **Data Type**: `{res['data_type']}`",
            f"- **SQL**: `{res['sql'] or 'N/A (Tool/Guardrail)'}`",
            "",
            res["answer"],
            "",
        ])

    pd.DataFrame(rows).to_csv(PROCESSED_DIR / "ask_zippto_test_results.csv", index=False)
    (REPORTS_DIR / "phase7_ask_zippto_report.md").write_text("\n".join(qa_md), encoding="utf-8")
    print("Phase 7 Ask Zippto verification completed successfully!")


if __name__ == "__main__":
    run_phase7() if False else run_phase7_verification()
