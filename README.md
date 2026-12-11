# Enterprise Agentic RAG

An agentic retrieval-augmented generation (RAG) application with a Streamlit chat interface and a FastAPI backend. It ingests local documents, indexes their text in Qdrant, retrieves and reranks relevant passages, and uses language models to produce answers with source context.

## Features

- Streamlit chat interface with per-session conversation history.
- FastAPI endpoints for health checking, graph visualization, and RAG queries.
- LangGraph workflow for query planning, retrieval, and response generation.
- NeMo Guardrails to screen incoming questions.
- PDF, HTML, TXT, Markdown, DOCX, and PPTX ingestion.
- Gemini embeddings when configured, with a Sentence Transformers fallback.
- Qdrant vector search and FlashRank reranking.
- Optional Logfire tracing.

## Architecture

```text
Streamlit UI (ui/app.py)
        |
        | POST /query
        v
FastAPI (app/main.py)
        |
        +--> NeMo Guardrails
        +--> LangGraph planner
                |
                +--> Qdrant retrieval --> FlashRank reranking
                |
                +--> LLM response generation
```

The backend's conversational memory uses LangGraph's in-memory `MemorySaver`. It is temporary and is lost when the backend process restarts.

## Requirements

- Python 3.10 or newer
- A Qdrant instance and API key
- A Groq API key
- Cloudflare AI Gateway credentials configured for the Groq gateway integration
- A Gemini API key for Gemini embeddings (optional; Sentence Transformers is used if Gemini embeddings are unavailable)

Install the Python dependencies from `requirements.txt`.

## Setup

Run these commands from the repository root in PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create a `.env` file in the repository root and provide your own credentials:

```dotenv
QDRANT_CLUSTER_ENDPOINT=https://your-qdrant-instance.example
QDRANT_API_KEY=your-qdrant-api-key

GROQ_API_KEY=your-groq-api-key
GROQ_MODEL=llama-3.3-70b-versatile

CLOUDFLARE_ACCOUNT_ID=your-cloudflare-account-id
CLOUDFLARE_GATEWAY_ID=your-cloudflare-gateway-id
CLOUDFLARE_API_TOKEN=your-cloudflare-api-token

GEMINI_API_KEY=your-gemini-api-key
LOGFIRE_TOKEN=your-logfire-token
```

`GEMINI_API_KEY` and `LOGFIRE_TOKEN` are optional. Without a Gemini key, the embedding service attempts to use the local Sentence Transformers model. `GROQ_MODEL` is optional and defaults to `llama-3.3-70b-versatile`.

Keep `.env` private. Do not commit credentials or tokens to GitHub.

## Ingest documents

Place supported documents in `DATA/` or provide another directory path. Subdirectories whose names contain `true` or `noisy` are indexed with the corresponding source type.

```powershell
python -m app.ingestion.processor DATA
```

The ingestion process creates the `enterprise_rag` Qdrant collection if needed, parses and chunks supported files, generates embeddings, and upserts them into Qdrant. Processed chunk data is also written under `processed_data/`.

To delete and recreate the collection before ingesting, use the destructive `--wipe` option:

```powershell
python -m app.ingestion.processor --wipe DATA
```

Only use `--wipe` if you intend to delete the existing `enterprise_rag` collection and all of its indexed points.

## Run locally

Start the FastAPI backend from the repository root:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal, activate the virtual environment and start the Streamlit UI:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run ui/app.py
```

The UI defaults to `http://localhost:8000` for the backend. To use a different backend URL, set `BACKEND_URL` in the environment before launching Streamlit.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | Backend status message |
| `GET` | `/graph` | Mermaid-rendered workflow graph as a PNG |
| `POST` | `/query` | Run a question through the RAG workflow |

Example request:

```json
{
  "q": "How does the indexed documentation describe Kubernetes networking?",
  "thread_id": "example-session"
}
```

Example response shape:

```json
{
  "question": "How does the indexed documentation describe Kubernetes networking?",
  "answer": "Answer generated from the available context.",
  "thought_process": ["Intent: Technical", "Context Retrieved"],
  "status": "Response generated.",
  "sources": ["CONTENT: Retrieved document passage"]
}
```

The `thread_id` identifies a conversation for in-memory backend history. Use the same ID for follow-up questions in the same conversation.

## Deployment notes

The Streamlit interface and FastAPI backend are separate processes. Deploy them as separate Python services, configure the backend URL for the UI, and add credentials as each hosting provider's environment variables or secrets. The existing Streamlit app is not directly deployable to Vercel as-is; use a host that supports Streamlit for the UI and a Python-capable host for the API.

## Data and secrets

Do not upload `.env`, `.venv/`, private documents, or generated `processed_data/` files to a public repository. Review the project `.gitignore` and Git staging list before pushing. Make sure you have permission to publish any documents included in the repository.
