import streamlit as st
import datetime
import firebase_admin
from firebase_admin import credentials, firestore, auth
from dotenv import load_dotenv
import os

# --- Load .env file ---
load_dotenv()

# --- Streamlit Config ---
st.set_page_config(page_title="Streamlit Real-Time Chat", page_icon="💬")
st.title("💬 Streamlit Real-Time Chat App")
st.caption("Powered by Firebase Admin SDK + Firestore")

# --- Session State Initialization ---
if "app_state" not in st.session_state:
    st.session_state.app_state = "login"
if "messages" not in st.session_state:
    st.session_state.messages = []

# --- Firebase Admin Initialization ---
service_account = {
    "type": os.getenv("TYPE"),
    "project_id": os.getenv("PROJECT_ID"),
    "private_key_id": os.getenv("PRIVATE_KEY_ID"),
    "private_key": os.getenv("PRIVATE_KEY").replace("\\n", "\n"),
    "client_email": os.getenv("CLIENT_EMAIL"),
    "client_id": os.getenv("CLIENT_ID"),
    "auth_uri": os.getenv("AUTH_URI"),
    "token_uri": os.getenv("TOKEN_URI"),
    "auth_provider_x509_cert_url": os.getenv("AUTH_PROVIDER_X509_CERT_URL"),
    "client_x509_cert_url": os.getenv("CLIENT_X509_CERT_URL"),
}

if not firebase_admin._apps:
    cred = credentials.Certificate(service_account)
    firebase_admin.initialize_app(cred)

db = firestore.client()

# --- Authentication Functions ---
def signup_user(email, password):
    try:
        user = auth.create_user(email=email, password=password)
        st.session_state.user_id = user.uid
        st.session_state.username = email.split("@")[0]
        st.session_state.app_state = "chat"
        st.rerun()
    except Exception as e:
        st.error(f"Signup failed: {e}")

def login_user(email, password):
    st.warning("Direct email/password login requires Firebase REST API.")
    st.info("Currently, only signup is implemented. (Login requires REST API call)")

# --- Cleanup Function ---
def delete_old_messages():
    cutoff_time = datetime.datetime.now() - datetime.timedelta(hours=24)
    query = db.collection("chat_messages").where("timestamp", "<", cutoff_time.timestamp())
    docs = query.stream()
    batch = db.batch()
    count = 0
    for doc in docs:
        batch.delete(doc.reference)
        count += 1
    if count > 0:
        batch.commit()
        st.success(f"Cleaned {count} old messages")

# --- Login Screen ---
if st.session_state.app_state == "login":
    st.subheader("🔑 Login / Sign Up")
    email = st.text_input("Email")
    password = st.text_input("Password", type="password")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("Login", use_container_width=True):
            login_user(email, password)
    with col2:
        if st.button("Sign Up", use_container_width=True):
            signup_user(email, password)

# --- Chat Screen ---
elif st.session_state.app_state == "chat":
    st.header(f"Welcome, {st.session_state.username}!")
    st.caption(f"User ID: `{st.session_state.user_id}`")

    # 🔄 Auto-refresh every 2 seconds
    st.autorefresh(interval=2000, key="chat_refresh")

    # Load messages
    messages_ref = db.collection("chat_messages").order_by("timestamp")
    messages = [doc.to_dict() for doc in messages_ref.stream()]
    st.session_state.messages = messages

    # Display messages
    chat_container = st.container()
    with chat_container:
        for msg in st.session_state.messages:
            role = "user" if msg["user_id"] == st.session_state.user_id else "assistant"
            with st.chat_message(role):
                st.write(f"**{msg['user']}**: {msg['content']}")
                st.caption(datetime.datetime.fromtimestamp(msg["timestamp"]).strftime("%Y-%m-%d %H:%M:%S"))

    # Input box
    if prompt := st.chat_input("Type a message..."):
        msg_data = {
            "user": st.session_state.username,
            "content": prompt,
            "timestamp": datetime.datetime.now().timestamp(),
            "user_id": st.session_state.user_id
        }
        db.collection("chat_messages").add(msg_data)
        st.rerun()

    # Cleanup old messages (every 60s)
    if "last_cleanup" not in st.session_state or (datetime.datetime.now() - st.session_state.get("last_cleanup", datetime.datetime.min)).seconds > 60:
        delete_old_messages()
        st.session_state.last_cleanup = datetime.datetime.now()

    # Logout button
    if st.button("Logout", type="primary"):
        st.session_state.clear()
        st.rerun()
