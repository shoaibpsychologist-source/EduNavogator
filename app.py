"""Streamlit chat UI for EduNavigator PK.

  streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from edunavigator.agent import SYSTEMS, Agent
from edunavigator.config import get_settings
from edunavigator.riasec import DIMENSIONS

st.set_page_config(page_title="EduNavigator PK", layout="wide")

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Settings")
    system = st.selectbox("System", SYSTEMS, index=SYSTEMS.index("FULL"),
                          help="FULL = normalization + retrieval + Socratic prompt + guardrails")
    dry_run = st.toggle("Dry-run (no API calls)", value=get_settings().dry_run)
    show_debug = st.toggle("Show pipeline details", value=True)
    if st.button("New conversation"):
        st.session_state.messages = []
        st.session_state.history = []
        st.session_state.last_turn = None
    st.caption("Exploration, not prescription. Always verify merit, fees and dates on official portals.")

settings = get_settings(dry_run=dry_run)
if not settings.dry_run and (not settings.api_key or not settings.model):
    st.error("GEMINI_API_KEY and GEMINI_MODEL must be set in .env (see .env.example), "
             "or switch on dry-run mode.")
    st.stop()

key = (system, settings.dry_run)
if st.session_state.get("agent_key") != key:
    st.session_state.agent = Agent(system, settings=settings)
    st.session_state.agent_key = key
st.session_state.setdefault("messages", [])
st.session_state.setdefault("history", [])
st.session_state.setdefault("last_turn", None)

# ------------------------------------------------------------------ main
st.title("EduNavigator PK")
st.write("A Socratic, Roman Urdu-aware career counselor for Pakistani students. "
         "Type in English, Roman Urdu or both.")

chat_col, info_col = st.columns([3, 2]) if show_debug else (st.container(), None)

with chat_col:
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

prompt = st.chat_input("e.g. Mujhe biology pasand hai lekin samajh nahi aa raha konsa group lun")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with chat_col:
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    turn = st.session_state.agent.respond(prompt, st.session_state.history)
                except Exception as exc:
                    st.error(f"{type(exc).__name__}: {exc}")
                    st.stop()
            final = turn.final
            parts = [final.get("reply", "")]
            if final.get("suggested_tracks"):
                parts.append("\n**Tracks to explore (tentative):**")
                parts += [f"- `{t['track_id']}`: {t.get('reason', '')}" for t in final["suggested_tracks"]]
            if final.get("sources"):
                parts.append("\n**Verify on official sources:**")
                parts += [f"- {s}" for s in final["sources"][:5]]
            content = "\n".join(parts)
            st.markdown(content)
    st.session_state.messages.append({"role": "assistant", "content": content})
    st.session_state.history.append({"role": "user", "text": turn.model_input})
    st.session_state.history.append({"role": "model", "text": final.get("reply", "")})
    st.session_state.last_turn = turn

if info_col is not None and st.session_state.last_turn is not None:
    t = st.session_state.last_turn
    with info_col:
        st.subheader("Pipeline details (last turn)")
        st.caption(f"Response source: {t.llm_source}")
        if t.replacements:
            st.markdown("**Roman Urdu normalization**")
            st.code(t.normalized_query)
            st.write(", ".join(f"{a} -> {b}" for a, b in t.replacements))
        if t.riasec and t.riasec.get("scores"):
            st.markdown("**Informal interest signal (not a test)**")
            st.bar_chart({DIMENSIONS[k].split(" (")[0]: v for k, v in t.riasec["scores"].items()})
        if t.hits:
            st.markdown("**Retrieved knowledge-base entries**")
            for h in t.hits:
                flag = "unverified" if h["verify"] else f"verified {h['last_verified']}"
                st.write(f"- {h['name']} (score {h['score']}, {flag}) - {h['source_url']}")
        if t.guardrails:
            st.markdown("**Guardrails**")
            st.json(t.guardrails)
