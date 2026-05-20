# triage_ai_agent

Support Triage AI service:
- Fetches Jira tickets by key (Jira Service Management-compatible)
- Retrieves relevant Confluence runbook snippets via FAISS + OpenAI embeddings
- Classifies tickets (priority/category/team) and generates a draft customer reply with citations
- Exposes a FastAPI endpoint with OpenAPI docs

## Setup
1) Create `.env`

Copy `.env.example` to `.env` and fill in:
- `OPENAI_API_KEY`
- `SERVICE_API_KEY`
- `ATLASSIAN_BASE_URL`, `ATLASSIAN_EMAIL`, `ATLASSIAN_API_TOKEN`
- `CONFLUENCE_SPACE_KEYS` (comma-separated)

2) Install dependencies (local dev)

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
```

## Build the runbook index
1) Sync runbooks from Confluence

```bash
python scripts/sync_confluence.py
```

This writes cached pages to `data/confluence/pages.jsonl`.

2) Build the FAISS index

```bash
python scripts/build_index.py
```

This writes the persisted FAISS index under `data/index/`.

## Run the API

### Docker (recommended)
```bash
docker compose up --build
```

### Local
```bash
uvicorn app.main:app --reload --port 8000
```

OpenAPI docs:
- http://localhost:8000/docs

## Triage API

### Triage a Jira ticket by key
```bash
curl -sS -X POST http://localhost:8000/v1/triage \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: YOUR_SERVICE_API_KEY' \
  -d '{"jira_key":"ABC-123"}'
```

### Triage direct text
```bash
curl -sS -X POST http://localhost:8000/v1/triage \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: YOUR_SERVICE_API_KEY' \
  -d '{"ticket":{"subject":"Login broken","body":"Users see 500 when signing in"}}'
```
