import logging
import sys
from datetime import datetime
from pathlib import Path

# `streamlit run src/app.py` puts src/ on the path, not the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st

from src.db.repo import DB_PATH, initialize_database
from src.dialogue.manager import process_message
from src.dialogue.state import ConversationState
from src.tools.validator import ROLES, START_DATE


logging.basicConfig(level=logging.INFO)


# --------------------------------
# 1. Configure Streamlit page
# --------------------------------

st.set_page_config(
    page_title="Community Sports Tournament Assistant",
    page_icon="🏆",
    layout="centered"
)


# --------------------------------
# 2. Display application title
# --------------------------------

st.title("🏆 Community Sports Tournament Assistant")

st.write(
    "I can help you schedule matches, check availability, "
    "record scores, manage disputes and view tournament standings."
)


# --------------------------------
# 3. Initialize database and conversation state
# --------------------------------

if not DB_PATH.exists():
    initialize_database()

if "conversation_state" not in st.session_state:
    st.session_state.conversation_state = ConversationState()


# --------------------------------
# 4. Display previous messages
# --------------------------------

conversation = st.session_state.conversation_state

st.sidebar.selectbox(
    "Role",
    ROLES,
    index=ROLES.index(conversation.role),
    key="role"
)
conversation.role = st.session_state.role

st.sidebar.caption(f"Day 1 = {START_DATE.isoformat()} (all times IST)")

if conversation.conversation_history:
    transcript = "\n\n".join(
        f"{'You' if m['role'] == 'user' else 'Assistant'}: {m['message']}"
        for m in conversation.conversation_history
    )
    st.sidebar.download_button(
        "Download transcript",
        data=transcript,
        file_name=f"transcript_{datetime.now():%Y%m%d_%H%M%S}.txt",
        mime="text/plain"
    )

for message in conversation.conversation_history:

    if message["role"] == "user":
        with st.chat_message("user"):
            st.write(message["message"])

    else:
        with st.chat_message("assistant"):
            st.write(message["message"])


# --------------------------------
# 5. Accept user input
# --------------------------------

user_message = st.chat_input("Type your message here...")

if user_message:

    # Show the user's message right away, with a spinner while we wait
    with st.chat_message("user"):
        st.write(user_message)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = process_message(
                conversation,
                user_message
            )

    st.rerun()


# --------------------------------
# 6. Reset conversation
# --------------------------------

if st.sidebar.button("Start New Conversation"):

    st.session_state.conversation_state = ConversationState()

    st.rerun()