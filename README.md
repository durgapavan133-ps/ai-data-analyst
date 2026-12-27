# Intelligent AI Data Analyst

Explore small CSV datasets through a constrained natural-language query plan. Offline mode uses a deterministic rule-based parser. Optional LLM mode generates a validated JSON plan and never executes model-generated SQL or code.

## Architecture

```mermaid
flowchart LR
    Client --> API[FastAPI]
    API --> Logic[Domain logic]
    Logic --> Data[Model or persistent storage]
```

## Features and examples

- Profile column types, missing values, distinct values and row count.
- Query count, sum, mean, min, max, missing; group by an existing column.
- Configure `LLM_CHAT_URL`, `LLM_API_KEY`, and `LLM_MODEL` locally for optional OpenAI-compatible chat API mode. The question and column names (not the CSV rows) are transmitted when `use_llm` is true.
- Validate plans against the data schema before execution.

```bash
curl -X POST http://localhost:8000/analyze -H "Content-Type: application/json" -d '{"csv":"region,sales\nEast,10\nWest,12\nEast,15","question":"total sales by region"}'
```

The default mode supports a deliberate, finite grammar. It is not an unrestricted natural-language analytics engine; charting and multi-file joins are potential next steps. Optional LLM integration requires a compatible configured provider and was not exercised with live credentials.

## Setup

Python 3.11 or 3.12 recommended.

```bash
python -m venv .venv
# Activate the environment (Windows: .venv\Scripts\activate; macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for interactive API requests.

## Automated tests

```bash
python -m unittest discover -v
```

## Docker

```bash
docker build -t ai-data-analyst .
docker run --rm -p 127.0.0.1:8000:8000 ai-data-analyst
```

Local educational project; do not deploy publicly without authentication, access controls and security review. The code was AI-assisted; review, modify and understand it before representing it as your own work.
