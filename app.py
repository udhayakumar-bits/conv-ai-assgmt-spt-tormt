import streamlit as st
from src.chatbot.intent_handler import detect_intent
from src.chatbot.entity_extraction import extract_entities
from src.chatbot.response_generator import ask_for_missing_information
from src.chatbot.conversation_state import ConversationState

st.set_page_config(page_title="Group 70 Tournament Coordinator", page_icon="🏆")
st.title("🏆 Community Sports Tournament Coordinator")
st.caption("Group 70 – Phase I prototype")
if "state" not in st.session_state:
    st.session_state.state = ConversationState()
if "messages" not in st.session_state:
    st.session_state.messages = []
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
text = st.chat_input("Ask about schedules, matches, scores or disputes...")
if text:
    st.session_state.messages.append({"role": "user", "content": text})
    with st.chat_message("user"):
        st.write(text)
    intent = detect_intent(text)
    entities = extract_entities(text)
    st.session_state.state.update(intent=intent, entities=entities, last_user_message=text)
    if intent == "UNKNOWN":
        reply = "I couldn't identify that request. Try asking to view a schedule, schedule a match, check availability, record a score, manage a dispute, or view standings."
    else:
        reply = f"I understood **{intent}**. Extracted details: `{entities or 'none detected'}`. The backend is not connected yet, so no tournament data has been changed."
        missing = ask_for_missing_information(intent, entities)
        if missing:
            reply += "\n\nI still need: **" + ", ".join(missing) + "**."
    st.session_state.messages.append({"role": "assistant", "content": reply})
    with st.chat_message("assistant"):
        st.markdown(reply)
