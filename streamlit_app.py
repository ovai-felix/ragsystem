"""Streamlit demo UI for the RAG system."""

import json
import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://localhost:8000")


# --- Session state init ---

if "jwt" not in st.session_state:
    st.session_state.jwt = None
if "session_id" not in st.session_state:
    st.session_state.session_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "debug_mode" not in st.session_state:
    st.session_state.debug_mode = False


def api_headers():
    headers = {"Content-Type": "application/json"}
    if st.session_state.jwt:
        headers["Authorization"] = f"Bearer {st.session_state.jwt}"
    return headers


# --- Auth page ---


def show_auth_page():
    st.title("RAG System")
    tab_login, tab_register = st.tabs(["Login", "Register"])

    with tab_login:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")
            if submitted and username and password:
                resp = requests.post(
                    f"{API_URL}/auth/token",
                    json={"username": username, "password": password},
                    timeout=10,
                )
                if resp.status_code == 200:
                    st.session_state.jwt = resp.json()["access_token"]
                    st.rerun()
                else:
                    st.error("Invalid credentials")

    with tab_register:
        with st.form("register_form"):
            new_user = st.text_input("New username")
            new_pass = st.text_input("New password", type="password")
            reg_submitted = st.form_submit_button("Register")
            if reg_submitted and new_user and new_pass:
                resp = requests.post(
                    f"{API_URL}/auth/register",
                    json={"username": new_user, "password": new_pass},
                    timeout=10,
                )
                if resp.status_code == 201:
                    st.success("Account created! Please login.")
                elif resp.status_code == 409:
                    st.error("Username already exists")
                else:
                    st.error(f"Registration failed: {resp.text}")


# --- Sidebar ---


def show_sidebar():
    with st.sidebar:
        st.header("Settings")

        if st.button("New Chat"):
            st.session_state.session_id = None
            st.session_state.messages = []
            st.rerun()

        st.session_state.debug_mode = st.toggle("Debug mode", value=st.session_state.debug_mode)

        st.divider()

        # File upload
        st.subheader("Upload Document")
        uploaded_file = st.file_uploader(
            "Choose a file",
            type=["pdf", "txt", "md", "html", "docx"],
        )
        if uploaded_file is not None:
            if st.button("Ingest"):
                files = {"file": (uploaded_file.name, uploaded_file.getvalue())}
                resp = requests.post(
                    f"{API_URL}/ingest",
                    files=files,
                    headers={"Authorization": f"Bearer {st.session_state.jwt}"},
                    timeout=120,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    st.success(
                        f"Ingested {data['filename']}: "
                        f"{data['chunks_created']} chunks in {data['elapsed_seconds']:.1f}s"
                    )
                else:
                    st.error(f"Ingestion failed: {resp.text}")

        st.divider()

        # Sources list
        st.subheader("Sources")
        if st.button("Refresh sources"):
            resp = requests.get(
                f"{API_URL}/sources",
                headers=api_headers(),
                timeout=10,
            )
            if resp.status_code == 200:
                sources = resp.json()
                if sources:
                    for s in sources:
                        st.text(f"{s['source_path']} ({s['chunk_count']} chunks)")
                else:
                    st.info("No sources ingested yet")

        st.divider()
        if st.button("Logout"):
            st.session_state.jwt = None
            st.session_state.session_id = None
            st.session_state.messages = []
            st.rerun()


# --- Chat interface ---


def show_chat():
    st.title("RAG Chat")

    # Display chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant" and st.session_state.debug_mode:
                if "citations" in msg:
                    with st.expander("Sources"):
                        for c in msg["citations"]:
                            st.markdown(
                                f"**{c['source_path']}** (score: {c.get('score', 'N/A')})\n\n"
                                f"```\n{c.get('snippet', '')}\n```"
                            )
                if "debug" in msg:
                    with st.expander("Debug info"):
                        st.json(msg["debug"])

    # Chat input
    if prompt := st.chat_input("Ask a question..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            placeholder = st.empty()
            full_response = ""
            citations = []
            debug_info = {}

            try:
                payload = {"query": prompt}
                if st.session_state.session_id:
                    payload["session_id"] = st.session_state.session_id

                resp = requests.post(
                    f"{API_URL}/chat/stream",
                    json=payload,
                    headers=api_headers(),
                    stream=True,
                    timeout=60,
                )

                if resp.status_code == 401:
                    st.error("Session expired. Please login again.")
                    st.session_state.jwt = None
                    st.rerun()
                    return

                resp.raise_for_status()

                for line in resp.iter_lines(decode_unicode=True):
                    if not line or not line.startswith("data: "):
                        continue
                    data = json.loads(line[6:])

                    if data["type"] == "sources":
                        citations = data.get("citations", [])
                        st.session_state.session_id = data.get("session_id")
                        debug_info = {
                            "session_id": data.get("session_id"),
                            "rewritten_query": data.get("rewritten_query"),
                            "low_confidence": data.get("low_confidence"),
                        }
                    elif data["type"] == "token":
                        full_response += data["content"]
                        placeholder.markdown(full_response + "...")
                    elif data["type"] == "done":
                        placeholder.markdown(full_response)

            except requests.exceptions.ConnectionError:
                full_response = "Could not connect to the API server. Is it running?"
                placeholder.markdown(full_response)

            msg_data = {
                "role": "assistant",
                "content": full_response,
                "citations": citations,
                "debug": debug_info,
            }
            st.session_state.messages.append(msg_data)

            if st.session_state.debug_mode:
                if citations:
                    with st.expander("Sources"):
                        for c in citations:
                            st.markdown(
                                f"**{c['source_path']}**\n\n"
                                f"```\n{c.get('snippet', '')}\n```"
                            )
                if debug_info:
                    with st.expander("Debug info"):
                        st.json(debug_info)


# --- Main ---


def main():
    st.set_page_config(page_title="RAG System", page_icon="", layout="wide")

    if not st.session_state.jwt:
        show_auth_page()
    else:
        show_sidebar()
        show_chat()


if __name__ == "__main__":
    main()
