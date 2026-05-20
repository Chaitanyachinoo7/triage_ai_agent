# Runbook — How to Run the Application

## 1) Prerequisites
Choose one of the following run modes:

### Option A: Docker (recommended)
- Docker with Compose support

### Option B: Local Python
- Python 3.11+
- Ability to install pip dependencies

## 2) Configure Environment Variables

Step 1: Create a `.env` file
1. Copy [.env.example](file:///workspace/.env.example) to `.env` in the repository root.
2. Fill in values:
   - `OPENAI_API_KEY`
   - `SERVICE_API_KEY`
   - `ATLASSIAN_BASE_URL`, `ATLASSIAN_EMAIL`, `ATLASSIAN_API_TOKEN`
   - `CONFLUENCE_SPACE_KEYS` (comma-separated space keys)

Step 2: (Optional) Customize indexing and retrieval settings
- `CONFLUENCE_CQL`: override the default Confluence search query if you want strict filtering.
- `INDEX_DIR`: where the FAISS index is stored (default `data/index`).
- `CONFLUENCE_CACHE_DIR`: where Confluence pages cache is stored (default `data/confluence`).
- `TOP_K`: number of snippets retrieved per request (default `5`).

Config is loaded by [Settings](file:///workspace/app/settings.py#L8-L41).

## 3) Build the Runbook Index (Required Before /v1/triage Works)
The API can start without an index, but `POST /v1/triage` will return 503 until the FAISS index exists.

### Step 1: Sync runbooks from Confluence
This writes cached pages to `data/confluence/pages.jsonl`.

Local:
```bash
python scripts/sync_confluence.py
```

What this does:
- Calls [ConfluenceClient.search_pages](file:///workspace/app/integrations/confluence_client.py#L38-L66)
- Converts Confluence HTML to plain text
- Writes one JSON object per line into `pages.jsonl`

### Step 2: Build the FAISS index
This writes the persisted FAISS index under `data/index/`.

Local:
```bash
python scripts/build_index.py
```

What this does:
- Reads `data/confluence/pages.jsonl`
- Chunks text and embeds it
- Saves FAISS files into `data/index/`
- Writes `data/index/index_meta.json` with build metadata

See: [build_index.py](file:///workspace/scripts/build_index.py), [build_and_save_faiss_index](file:///workspace/app/rag/indexing.py#L81-L104)

## 4) Run the API

### Option A: Run with Docker Compose

Step 1: Start the service
```bash
docker compose up --build
```

Step 2: Confirm it is reachable
```bash
curl -sS http://localhost:8000/healthz
```

Notes:
- [docker-compose.yml](file:///workspace/docker-compose.yml) mounts `./data` into the container at `/app/data`, so the index/cache persist across runs.
- The container starts uvicorn using the [Dockerfile](file:///workspace/Dockerfile).

### Option B: Run locally with Uvicorn

Step 1: Install dependencies
```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
```

Step 2: Start the server
```bash
uvicorn app.main:app --reload --port 8000
```

Step 3: Confirm it is reachable
```bash
curl -sS http://localhost:8000/healthz
```

## 5) Use the API

### 5.1 OpenAPI docs
- http://localhost:8000/docs

### 5.2 Call POST /v1/triage (API key required)
The endpoint is protected by `X-API-Key` and checks it using [require_api_key](file:///workspace/app/main.py#L15-L21).

#### A) Triage a Jira issue by key
```bash
curl -sS -X POST http://localhost:8000/v1/triage \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: YOUR_SERVICE_API_KEY' \
  -d '{"jira_key":"ABC-123"}'
```

#### B) Triage direct text
```bash
curl -sS -X POST http://localhost:8000/v1/triage \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: YOUR_SERVICE_API_KEY' \
  -d '{"ticket":{"subject":"Login broken","body":"Users see 500 when signing in"}}'
```

Request/response shapes are defined in [models.py](file:///workspace/app/models.py).

## 6) Troubleshooting

### Symptom: POST /v1/triage returns 401
Cause:
- Missing or incorrect `X-API-Key` header.

Fix:
- Set `SERVICE_API_KEY` in `.env`.
- Send `X-API-Key: <SERVICE_API_KEY>` in requests.

See: [require_api_key](file:///workspace/app/main.py#L15-L21), [test_api_auth.py](file:///workspace/tests/test_api_auth.py#L6-L27)

### Symptom: POST /v1/triage returns 503 with “Vector index not available”
Cause:
- `INDEX_DIR` does not exist at startup, so the app does not load the FAISS vectorstore and does not create an agent.

Fix:
1. Run `python scripts/sync_confluence.py`
2. Run `python scripts/build_index.py`
3. Restart the API

See: [main.py](file:///workspace/app/main.py#L34-L50), [503 detail](file:///workspace/app/main.py#L72-L77)

### Symptom: Confluence sync fails (401/403)
Cause:
- Incorrect Atlassian credentials or missing Confluence permissions.

Fix:
- Re-check `ATLASSIAN_BASE_URL`, `ATLASSIAN_EMAIL`, `ATLASSIAN_API_TOKEN`.
- Confirm the user has permission to read the target spaces/pages.

### Symptom: Jira fetch fails (404)
Cause:
- Issue key does not exist or the user lacks permission.

Fix:
- Confirm the issue key is correct.
- Confirm the Atlassian account has access to the project.

See: [JiraClient.get_issue](file:///workspace/app/integrations/jira_client.py#L33-L45)

