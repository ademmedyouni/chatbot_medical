import streamlit as st
import pandas as pd
import chromadb
from chromadb.utils import embedding_functions
import ollama
import sqlite3
import hashlib
import logging
from datetime import datetime
import re
import os

# Force Ollama to use GPU
os.environ["OLLAMA_USE_GPU"] = "1"
# Setup logging for debugging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "username" not in st.session_state:
    st.session_state.username = None
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None

# -------------------
# ChromaDB Setup
# -------------------
CHROMA_DB_PATH = "chroma_csv_db"
COLLECTION_NAME = "medical_data"

client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
embedding_fn = embedding_functions.DefaultEmbeddingFunction()

try:
    collection = client.get_collection(COLLECTION_NAME)
    st.success("✅ Loaded existing knowledge base.")
except:
    st.warning("📄 Loading CSV for the first time...")
    try:
        df = pd.read_csv("train.csv")  # Make sure this CSV exists
        docs = [" | ".join([f"{col}: {row[col]}" for col in df.columns]) for i, row in df.iterrows()]
        collection = client.create_collection(name=COLLECTION_NAME, embedding_function=embedding_fn)
        BATCH_SIZE = 5000
        for start in range(0, len(docs), BATCH_SIZE):
            end = start + BATCH_SIZE
            collection.add(ids=[str(i) for i in range(start, end)], documents=docs[start:end])
        st.success("✅ Knowledge base created and saved.")
    except FileNotFoundError:
        st.error("❌ train.csv not found. Please ensure the file exists in the same directory.")
        st.stop()

# -------------------
# Database Functions
# -------------------
def get_db_connection():
    conn = sqlite3.connect("users.db")
    conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key support
    return conn

def create_tables():
    conn = get_db_connection()
    c = conn.cursor()
    # Users table
    c.execute('''
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    # Conversations table
    c.execute('''
        CREATE TABLE IF NOT EXISTS conversations(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    # Chat history table
    c.execute('''
        CREATE TABLE IF NOT EXISTS history(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(conversation_id) REFERENCES conversations(id)
        )
    ''')
    conn.commit()
    conn.close()
    logger.info("Database tables created successfully.")

def delete_conversation(conversation_id):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        # Delete from history first, then from conversations
        c.execute("DELETE FROM history WHERE conversation_id=?", (conversation_id,))
        c.execute("DELETE FROM conversations WHERE id=?", (conversation_id,))
        conn.commit()
        logger.info(f"Conversation {conversation_id} deleted successfully.")
        return True  # Indicate success
    except sqlite3.Error as e:
        logger.error(f"Error deleting conversation {conversation_id}: {e}")
        return False  # Indicate failure
    finally:
        conn.close()

def fix_users_table():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("PRAGMA table_info(users)")
    columns = [info[1] for info in c.fetchall()]
    if 'id' not in columns:
        logger.info("Adding id column to users table")
        c.execute('''
            CREATE TABLE users_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        ''')
        c.execute('''
            INSERT INTO users_new (username, password)
            SELECT username, password FROM users
        ''')
        c.execute("DROP TABLE users")
        c.execute("ALTER TABLE users_new RENAME TO users")
        conn.commit()
        st.success("✅ Users table schema updated.")
    conn.close()

def fix_history_table():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("PRAGMA table_info(history)")
    columns = [info[1] for info in c.fetchall()]
    if 'conversation_id' not in columns:
        logger.info("Adding conversation_id column to history table")
        c.execute('''
            CREATE TABLE history_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id),
                FOREIGN KEY(conversation_id) REFERENCES conversations(id)
            )
        ''')
        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='conversations'")
        if not c.fetchone():
            c.execute('''
                CREATE TABLE conversations(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(user_id) REFERENCES users(id)
                )
            ''')
        c.execute("SELECT id, user_id, question, answer, timestamp FROM history")
        old_history = c.fetchall()
        for row in old_history:
            old_id, user_id, question, answer, timestamp = row
            c.execute("INSERT INTO conversations (user_id, title) VALUES (?, ?)", 
                     (user_id, f"Migrated Conversation {timestamp}"))
            conversation_id = c.lastrowid
            c.execute('''
                INSERT INTO history_new (conversation_id, user_id, question, answer, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (conversation_id, user_id, question, answer, timestamp))
        c.execute("DROP TABLE history")
        c.execute("ALTER TABLE history_new RENAME TO history")
        conn.commit()
        st.success("✅ History table schema updated.")
    conn.close()

def add_user(username, password):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        conn.commit()
    except sqlite3.Error as e:
        logger.error(f"Error adding user {username}: {e}")
        raise
    finally:
        conn.close()

def get_user(username, password):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        data = c.fetchone()
    except sqlite3.Error as e:
        logger.error(f"Error fetching user {username}: {e}")
        data = None
    finally:
        conn.close()
    return data

def create_new_conversation(user_id, username, question):
    conn = get_db_connection()
    c = conn.cursor()
    title = (question[:30] + "...") if len(question) > 30 else question
    if not title.strip():
        title = f"Conversation {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    c.execute("INSERT INTO conversations (user_id, title) VALUES (?, ?)", (user_id, title))
    conversation_id = c.lastrowid
    conn.commit()
    conn.close()
    logger.info(f"New conversation created for {username}: {title}")
    return conversation_id

def get_conversations(username):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("""
            SELECT c.id, c.title, c.timestamp
            FROM conversations c
            WHERE c.user_id = (SELECT id FROM users WHERE username=?)
            ORDER BY c.timestamp DESC
        """, (username,))
        conversations = c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Database error while fetching conversations for {username}: {e}")
        st.error(f"❌ Failed to retrieve conversations: {e}")
        conversations = []
    finally:
        conn.close()
    return conversations

def save_chat_history(username, conversation_id, question, answer):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id FROM users WHERE username=?", (username,))
        result = c.fetchone()
        if result:
            user_id = result[0]
            if conversation_id is None:
                conversation_id = create_new_conversation(user_id, username, question)
            c.execute("INSERT INTO history (conversation_id, user_id, question, answer) VALUES (?, ?, ?, ?)", 
                     (conversation_id, user_id, question, answer))
            conn.commit()
        else:
            logger.error(f"No user found with username: {username}")
            st.error("❌ User not found. Please log in again.")
            conversation_id = None
    except sqlite3.Error as e:
        logger.error(f"Database error while saving history for {username}: {e}")
        st.error(f"❌ Failed to save chat history: {e}")
        conversation_id = None
    finally:
        conn.close()
    return conversation_id

def get_chat_history(username, conversation_id):
    if conversation_id is None:
        return []  # No history for unsaved conversations
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("""
            SELECT question, answer, timestamp 
            FROM history 
            WHERE user_id = (SELECT id FROM users WHERE username=?) 
            AND conversation_id = ?
            ORDER BY timestamp ASC
        """, (username, conversation_id))
        rows = c.fetchall()
    except sqlite3.Error as e:
        logger.error(f"Database error while fetching history for {username}: {e}")
        st.error(f"❌ Failed to retrieve chat history: {e}")
        rows = []
    finally:
        conn.close()
    return rows

# -------------------
# Password Hashing
# -------------------
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# -------------------
# Helpers for context-aware LLM/RAG
# -------------------
def _recent_history_pairs(username, conversation_id, max_pairs=4):
    """
    Return the last `max_pairs` (Q,A) tuples for prompts.
    """
    rows = get_chat_history(username, conversation_id)  # [(q,a,ts), ...]
    if not rows:
        return []
    return rows[-max_pairs:]

def _history_as_text(pairs):
    """
    Render pairs into a concise text block for classification/rewrite.
    """
    lines = []
    for q, a, _ in pairs:
        lines.append(f"User: {q}")
        lines.append(f"Assistant: {a}")
    return "\n".join(lines)

def _rewrite_followup_to_standalone(question, history_text):
    """
    Rewrites a user's question to be standalone using recent history.
    Skips rewriting for greetings, thanks, or meta-questions.
    """
    question_clean = question.lower().strip()
    greetings_thanks = ["hi", "hello", "hey", "thanks", "thank you", "bye", "goodbye"]

    # 1️⃣ Skip rewriting for greetings/thanks
    if any(question_clean.startswith(word) for word in greetings_thanks):
        return question  # return as-is

    # 2️⃣ Skip rewriting for very short or meta-questions
    if len(question_clean.split()) <= 2:
        return question

    # 3️⃣ Otherwise, call LLM to rewrite
    prompt = f"""
You are a helpful assistant that rewrites the user's question to be standalone and explicit,
using the recent conversation context to resolve pronouns (e.g., "it", "they", "that").

Recent conversation:
{history_text if history_text.strip() else "(no prior messages)"}

Current question:
{question}

Task:
- If the question is ambiguous or refers to entities from context, rewrite it into a clear standalone question.
- If it is already standalone, return it unchanged.
Return only the rewritten question.
"""
    try:
        resp = ollama.chat(
            model="llama3",
            messages=[{"role": "user", "content": prompt}],
            options={"temperature": 0.0}
        )
        rewritten = resp["message"]["content"].strip()
        return rewritten if len(rewritten) >= 2 else question
    except Exception as e:
        logger.error(f"Rewrite error: {e}")
        return question


def classify_question(question, history_text=""):

    # Define simple keyword lists
    greetings = ["hi", "hello", "hey", "thanks", "thank you", "bye", "goodbye"]
    dataset_keywords = ["dataset", "data", "record", "table", "csv", "file", "summarize", "analysis", "statistics"]
    medical_keywords = ["cancer", "disease", "treatment", "symptom", "doctor", "medicine", "diagnosis"]

    # Clean input
    q_clean = question.lower().strip()

    # 1️⃣ Pure greeting (single word or exact phrase)
    if q_clean in greetings:
        return "greeting"

    # 2️⃣ Dataset keywords override (strong priority)
    if any(re.search(rf"\b{kw}\b", q_clean) for kw in dataset_keywords):
        return "dataset"

    # 3️⃣ Medical keywords check (only if no dataset keyword matched)
    if any(re.search(rf"\b{kw}\b", q_clean) for kw in medical_keywords):
        return "medical"

    # 4️⃣ Otherwise, ask the LLM (with better instructions)
    prompt = f"""
You are a classifier. Classify the following user input into one of:
- greeting (if it's only a greeting or polite closure)
- general (if it's casual or open-ended, not about dataset or medicine)
- medical (if it's about health, diseases, treatments, symptoms, etc.)
- dataset (if it's about dataset content, records, tables, statistics, or data analysis)

Important rules:
- If the user explicitly says "dataset", "data", "record", "table", or asks to summarize/describe the dataset, always choose dataset.
- Do not confuse medical context with dataset questions. If the question mentions both, choose dataset.

Conversation history:
{history_text if history_text.strip() else "(no prior context)"}

User question: "{question}"

Answer with only one label: greeting, general, medical, or dataset.
"""

    response = ollama.chat(model="llama3", messages=[{"role": "user", "content": prompt}])
    return response["message"]["content"].strip().lower()



def _llm_with_history(username, conversation_id, user_input):
    """
    Chatbot function that uses Ollama with conversation history.
    Conversation history is used for context.
    Stores messages as tuples (user_input, reply, timestamp) for UI rendering.
    Greetings and thanks are handled by the system prompt instructions.
    """
    import os
    import streamlit as st
    from datetime import datetime

    if "messages" not in st.session_state:
        st.session_state.messages = []

    system_prompt = f"""
You are a helpful and knowledgeable medical assistant chatbot. 
Your role is to:
- Provide clear, supportive, and medically accurate advice in simple language. 
- Always remind the user to consult a licensed doctor for any serious concerns. 
- Stay concise unless the user asks for details.
- If the user says greetings like "hi", "hello", "hey", 
  respond politely with something like "Hello {username}! 👋 How can I help you today?".
- If the user expresses gratitude like "thanks", "thank you", "thx", 
  respond briefly with a polite acknowledgment, e.g., "You're welcome! I'm here if you need more help."
- DO NOT generate new medical advice unless the user explicitly asks a question.
"""

    # Build message history for context
    messages = [{"role": "system", "content": system_prompt}]
    for msg in st.session_state.messages:
        if isinstance(msg, tuple):
            messages.append({"role": "user", "content": msg[0]})
            messages.append({"role": "assistant", "content": msg[1]})
        else:
            messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": user_input})

    try:
        # Force GPU
        os.environ["OLLAMA_USE_GPU"] = "1"

        response = ollama.chat(
            model="llama3",
            messages=messages
        )
        reply = response["message"]["content"]

        # Optional GPU status in reply
        gpu_status = "✅ Running on GPU" if os.environ.get("OLLAMA_USE_GPU") == "1" else "⚠️ Not using GPU"

    except Exception as e:
        reply = f"⚠️ Sorry, I encountered an error: {str(e)}"

    # Save message as tuple (user_input, reply, timestamp)
    #st.session_state.messages.append((user_input, reply, datetime.now()))

    return reply

def _rag_answer(resolved_question, mode="dataset", n_results=3):
    """
    Answer using RAG over Chroma. If no relevant documents are found, fall back to LLM-generated summary.
    mode: 'dataset' or 'medical'
    """
    try:
        # Query ChromaDB
        results = collection.query(query_texts=[resolved_question], n_results=n_results)
        docs_list = results.get("documents", [])
        docs = docs_list[0] if (docs_list and docs_list[0]) else []
        context = "\n".join(docs) if docs else ""

        if mode == "medical":
            if context.strip():
                # Use dataset context
                rag_prompt = f"""
You are a medical assistant. Use the dataset context and your knowledge to answer the question clearly.

Context:
{context}

Question: {resolved_question}

Rules:
1) Provide helpful medical advice or guidance where relevant.
2) Reference the dataset facts in your answer.
3) Format your response clearly.
4) Always recommend consulting a doctor for diagnosis or treatment.
"""
                resp = ollama.chat(
                    model="llama3",
                    messages=[{"role": "user", "content": rag_prompt}],
                    options={"temperature": 0.3}
                )
                return resp["message"]["content"]
            else:
                # No dataset context found, but still provide general medical guidance
                fallback_prompt = f"""
You are a knowledgeable medical assistant. The user asked:
{resolved_question}

There is no relevant dataset context available. Provide clear and safe medical advice or guidance where appropriate. 
Always include: 'Consult a doctor for diagnosis or treatment.'
"""
                resp = ollama.chat(
                    model="llama3",
                    messages=[{"role": "user", "content": fallback_prompt}],
                    options={"temperature": 0.3}
                )
                return resp["message"]["content"]

        else:  # dataset mode
            if context.strip():
                rag_prompt = f"""
You are a data assistant. Use ONLY the dataset context to answer the question.

Context:
{context}

Question: {resolved_question}

Rules:
- Be concise and factual.
"""
                resp = ollama.chat(
                    model="llama3",
                    messages=[{"role": "user", "content": rag_prompt}],
                    options={"temperature": 0.3}
                )
                return resp["message"]["content"]
            else:
                fallback_prompt = f"""
You are a data assistant. The user asked:
{resolved_question}

No dataset entries found. Provide a clear, concise explanation or summary that could help the user understand or interpret the topic.
"""
                resp = ollama.chat(
                    model="llama3",
                    messages=[{"role": "user", "content": fallback_prompt}],
                    options={"temperature": 0.3}
                )
                return resp["message"]["content"]

    except Exception as e:
        logger.error(f"RAG error: {e}")
        return "Sorry, I encountered an error while searching the knowledge base."


# -------------------
# Chatbot Function (History-aware classification + RAG when needed)
# -------------------
def ask_medical_bot(question, username, conversation_id, n_results=3):
    import re
    from datetime import datetime

    question = question.strip()
    if not question:
        return "Please enter a valid question."

    # Flexible greeting detection
    greetings = ["hi", "hello", "hey", "thanks", "thank you", "bye", "goodbye"]

    # Gather recent context for follow-up resolution
    pairs = _recent_history_pairs(username, conversation_id, max_pairs=4)
    history_text = _history_as_text(pairs)
    resolved_question = _rewrite_followup_to_standalone(question, history_text)

    # Check greetings in both original and resolved question
    if any(re.fullmatch(rf".*\b{g}\b.*", question.lower()) for g in greetings) or \
       any(re.fullmatch(rf".*\b{g}\b.*", resolved_question.lower()) for g in greetings):
        # Pass the original question directly to LLM without classifying
        reply = _llm_with_history(username, conversation_id, question)
        return reply

    # Classify the resolved question
    qtype = classify_question(resolved_question, history_text)
    logger.info(f"Classification: {qtype} | Resolved: {resolved_question}")

    # Route based on classification
    try:
        if qtype == "general":
            reply = _llm_with_history(username, conversation_id, resolved_question)
        elif qtype == "dataset":
            reply = _rag_answer(resolved_question, mode="dataset", n_results=n_results)
        elif qtype == "medical":
            reply = _rag_answer(resolved_question, mode="medical", n_results=n_results)
        else:
            reply = _llm_with_history(username, conversation_id, resolved_question)

        # Log only non-greeting responses
        st.session_state.messages.append((question, reply, datetime.now()))
        return reply

    except Exception as e:
        logger.error(f"Error in ask_medical_bot: {e}")
        return "Sorry, I encountered an error. Please try again."




# -------------------
# Signup Page
# -------------------
def signup_page():
    st.subheader("Create a new account")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Sign Up"):
        if username and password:
            hashed = hash_password(password)
            try:
                add_user(username, hashed)
                st.success("✅ Account created! Please log in.")
            except sqlite3.IntegrityError:
                st.error("❌ Username already exists.")
            except Exception as e:
                logger.error(f"Error during signup: {e}")
                st.error("❌ An error occurred during signup.")
        else:
            st.warning("Please fill all fields.")

# -------------------
# Login Page
# -------------------
def login_page():
    st.subheader("Login to your account")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        if username and password:
            hashed = hash_password(password)
            user = get_user(username, hashed)
            if user:
                st.session_state.update({
                    "logged_in": True,
                    "username": username,
                    "conversation_id": None,
                    "messages": []
                })
                st.rerun()
            else:
                st.error("❌ Invalid credentials.")
        else:
            st.warning("Please enter both fields.")
            
def chatbot_page():
    # Ensure messages is initialized
    if "messages" not in st.session_state:
        st.session_state.messages = []
    
    # Load conversation history if conversation_id exists
    if st.session_state.conversation_id is not None and not st.session_state.messages:
        st.session_state.messages = get_chat_history(
            st.session_state.username, 
            st.session_state.conversation_id
        )
    
    st.title("💬 Medical Data Chatbot")
    st.write(f"👋 Hello, **{st.session_state.username}**!")

    # Sidebar for conversation selection
    with st.sidebar:
        st.subheader("Conversations")
        if st.button("New Chat"):
            st.session_state.conversation_id = None
            st.session_state.messages = []
            st.rerun()

        conversations = get_conversations(st.session_state.username)
        if not conversations:
            st.info("No saved conversations yet.")
        else:
            for conv_id, title, timestamp in conversations:
                col1, col2 = st.columns([3, 1])
                with col1:
                    if st.button(f"{title} ({timestamp})", key=f"conv_{conv_id}"):
                        st.session_state.conversation_id = conv_id
                        st.session_state.messages = get_chat_history(
                            st.session_state.username, conv_id
                        )
                        st.rerun()
                with col2:
                    if st.button("🗑️", key=f"delete_{conv_id}"):
                        if delete_conversation(conv_id):
                            st.success("✅ Conversation deleted.")
                            # If the current one is deleted, clear it from session
                            if st.session_state.conversation_id == conv_id:
                                st.session_state.conversation_id = None
                                st.session_state.messages = []
                            st.rerun()

    # Show current conversation
    conversations = get_conversations(st.session_state.username)  # refresh for title lookup
    if st.session_state.conversation_id is not None:
        st.subheader(
            f"Conversation: {next((c[1] for c in conversations if c[0] == st.session_state.conversation_id), 'Current')}"
        )
    else:
        st.info("Start a new conversation by asking a question below.")

    # Chat container
    st.markdown('<div class="chat-container">', unsafe_allow_html=True)
    for q, a, _ in st.session_state.messages:
        # User message on the right
        st.markdown(f'''
            <div style="display:flex; justify-content:flex-end; margin:5px 0;">
                <div style="background-color:#253900; color:white; padding:10px; border-radius:15px; max-width:70%; word-wrap:break-word;">
                    {q}
                </div>
            </div>
        ''', unsafe_allow_html=True)

        # Assistant message on the left
        st.markdown(f'''
            <div style="display:flex; justify-content:flex-start; margin:5px 0;">
                <div style="background-color:#7A7A73; color:black; padding:10px; border-radius:15px; max-width:70%; word-wrap:break-word; border:1px solid #ddd;">
                    {a}
                </div>
            </div>
        ''', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # 🔥 Chat input (auto-clears after sending)
    if user_input := st.chat_input("Ask a question about the dataset:"):
        with st.spinner("Generating answer..."):
            answer = ask_medical_bot(
                user_input, st.session_state.username, st.session_state.conversation_id
            )
            conversation_id = save_chat_history(
                st.session_state.username,
                st.session_state.conversation_id,
                user_input,
                answer
            )
            st.session_state.conversation_id = conversation_id

            st.session_state.messages.append((user_input, answer, datetime.now()))

        st.rerun()

    if st.button("Logout"):
        st.session_state.clear()
        st.rerun()


# -------------------
# Main App Controller
# -------------------
def initialize_database():
    # Keep your original behavior; optionally you can always run fixers.
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
    if not c.fetchone():
        create_tables()
        fix_users_table()
        fix_history_table()
    conn.close()

initialize_database()

if st.session_state.logged_in:
    chatbot_page()
else:
    menu = ["Login", "Sign Up"]
    choice = st.sidebar.selectbox("Menu", menu)
    if choice == "Login":
        login_page()
    elif choice == "Sign Up":
        signup_page()
