"""Page 8: Ask Zippto AI Analyst."""

import sys
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent.parent
APP_DIR = BASE_DIR / "app"
sys.path = [p for p in sys.path if Path(p).resolve() != APP_DIR]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import streamlit as st
from app.components import render_page_header

from app.config import CUSTOM_CSS
from app.filters import render_sidebar_filters
from src.ask_zippto.assistant import AskZipptoAssistant

render_page_header("Ask Zippto — AI Business Analyst", "Evidence-Backed Natural-Language Querying over DuckDB, Forecasts, and NightOps Simulator", active_page="08_Ask_Zippto.py", badge="AI ANALYST", badge_tone="teal")

render_sidebar_filters()

if "ask_zippto_bot" not in st.session_state:
    st.session_state.ask_zippto_bot = AskZipptoAssistant()
if "ask_zippto_messages" not in st.session_state:
    st.session_state.ask_zippto_messages = []

bot: AskZipptoAssistant = st.session_state.ask_zippto_bot
st.caption(f"Engine mode: `{bot.llm_status['provider']}` | Read-only DuckDB + NightOps + Phase 5 Forecasts")

st.markdown("**Quick Questions:**")
q_cols = st.columns(4)
sample_qs = [
    "Are night deliveries profitable?",
    "Which city has the worst night margin?",
    "What if we charge ₹30 delivery fee?",
    "Compare current operations with the best NightOps scenario.",
]
selected_q = None
for idx, sq in enumerate(sample_qs):
    if q_cols[idx].button(sq, key=f"sq_{idx}"):
        selected_q = sq

user_q = st.chat_input("Ask a question about Zippto night delivery, unit economics, experiment, or forecasts...")
prompt = selected_q or user_q

if prompt:
    with st.spinner("Querying validated analytics & NightOps..."):
        res = bot.ask(prompt)
    st.session_state.ask_zippto_messages.append(res)

for msg in st.session_state.ask_zippto_messages:
    with st.chat_message("user"):
        st.write(msg["question"])
    with st.chat_message("assistant"):
        st.caption(f"Intent: `{msg['intent']}` | Data Type: `{msg['data_type']}`")
        st.markdown(msg["answer"])
        if msg.get("sql"):
            with st.expander("View Generated Read-Only SQL"):
                st.code(msg["sql"], language="sql")
        if msg.get("table") is not None and not msg["table"].empty:
            with st.expander("View Supporting Data Table"):
                st.dataframe(msg["table"], use_container_width=True, hide_index=True)
