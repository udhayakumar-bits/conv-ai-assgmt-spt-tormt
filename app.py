import streamlit as st

from src.chatbot.orchestrator import process_message
from src.chatbot.conversation_state import ConversationState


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
# 3. Initialize conversation state
# --------------------------------

if "conversation_state" not in st.session_state:
    st.session_state.conversation_state = ConversationState()


# --------------------------------
# 4. Display previous messages
# --------------------------------

conversation = st.session_state.conversation_state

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