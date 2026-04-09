# 🩺 Medical Chatbot with RAG Architecture

## 📌 Overview

This project is an intelligent **Medical Chatbot** built باستخدام **Retrieval-Augmented Generation (RAG)**.
It allows users to ask medical questions and receive **contextual, accurate, and relevant answers** based on a structured medical dataset.

The chatbot combines the power of **LLMs (Large Language Models)** with a **vector database (ChromaDB)** to ensure reliable and context-aware responses.

---

## 🚀 Features

* 💬 Natural language medical question answering
* 🧠 Context-aware conversations (chat memory)
* 🔍 Semantic search using embeddings
* 📚 Retrieval-Augmented Generation (RAG)
* 🔐 User authentication system (login/signup)
* 🗂️ Chat history storage and retrieval
* 🌐 Interactive web interface (Streamlit)

---

## 🏗️ System Architecture

```
User Input → Classification → Query Reformulation → 
ChromaDB Retrieval → LLM Generation → Response
```

### Main Components:

* **Frontend:** Streamlit
* **Backend:** Python
* **Vector DB:** ChromaDB
* **LLM:** Ollama
* **Database:** SQLite
* **ML/NLP:** Scikit-learn, Pandas

---

## 📊 Dataset

* 📁 Medical Q&A dataset
* 📌 ~17,500 questions
* 📂 16 categories (symptoms, treatment, causes, etc.)

### Dataset Structure:

| Column   | Description          |
| -------- | -------------------- |
| qtype    | Question category    |
| question | User question        |
| answer   | Corresponding answer |

---

## ⚙️ Installation

### 1. Clone the repository

```bash
git clone https://github.com/your-username/medical-chatbot-rag.git
cd medical-chatbot-rag
```

### 2. Create virtual environment

```bash
python -m venv venv
source venv/bin/activate  # (Linux/Mac)
venv\Scripts\activate     # (Windows)
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run Ollama (for LLM)

```bash
ollama run llama3
```

### 5. Launch the app

```bash
streamlit run app.py
```

---

## 🧠 How It Works

1. User asks a medical question
2. System classifies the question type
3. Reformulates follow-up questions if needed
4. Searches similar content using embeddings in ChromaDB
5. Retrieves relevant context
6. LLM generates a final response
7. Conversation is stored in SQLite

---

## 🔐 Database Schema

* **users** → authentication data
* **conversations** → chat sessions
* **history** → messages + metadata

---

## 📸 Screenshots

* Signup / Login page
* Chat interface
* Example Q&A

*(Add images here if needed)*

---

## 🔧 Technologies Used

* Python
* Streamlit
* ChromaDB
* Ollama (LLM)
* SQLite
* Pandas
* Scikit-learn

---

## 📈 Future Improvements

* ⚡ Caching for faster responses
* 🧪 Integration with medical APIs (PubMed)
* 🌍 Multilingual support
* 🧬 Image-based diagnosis (future AI extension)
* 🐳 Docker deployment

---

## ⚠️ Disclaimer

This chatbot is for **educational purposes only** and does not replace professional medical advice.

---
