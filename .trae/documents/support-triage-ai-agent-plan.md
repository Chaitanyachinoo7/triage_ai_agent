# Support Triage AI Agent — Implementation Plan

## Summary
Build a production-minded Support Triage AI service that:
- Fetches Jira Service Management (JSM) tickets (or accepts ticket text directly)
- Classifies tickets (priority, category, routing team)
- Retrieves relevant Confluence runbook snippets via RAG (FAISS + OpenAI embeddings)
- Generates a draft customer reply with citations to the retrieved runbooks
- Exposes everything through a FastAPI endpoint with Pydantic models and OpenAPI docs
- Runs locally via Docker (with persisted FAISS index storage)

## Current State Analysis
- The repository currently contains only [README.md](file:///workspace/README.md) and no application code.
- No Python tooling, dependency manifests, Docker assets, or tests exist yet.

## Proposed Changes

### 1) Project Structure + Tooling
Create a minimal, conventional Python service layout:
- `/workspace/app/` — application package
- `/workspace/app/main.py` — FastAPI app entrypoint
- `/workspace/app/settings.py` — configuration via environment variables
- `/workspace/app/models.py` — Pydantic request/response DTOs
- `/workspace/app/triage/` — triage agent orchestration (classification + retrieval + draft reply)
- `/workspace/app/rag/` — indexing + retrieval abstractions (FAISS, chunking, metadata)
- `/workspace/app/integrations/` — Atlassian (Confluence + Jira) clients
- `/workspace/scripts/` — one-off commands (build index, sync confluence)
- `/workspace/tests/` — pytest tests
- `/workspace/data/` — persisted index + cached docs (mounted volume in Docker)

Dependency management (decision):
- Use `requirements.txt` (plus `requirements-dev.txt`) for simplicity and Docker friendliness.
- Target Python 3.11 in Docker base image.

Add runtime assets:
- `/workspace/Dockerfile`
- `/workspace/docker-compose.yml` (mount `./data` to persist FAISS index between runs)
- `/workspace/.env.example` with all required environment variables (no secrets)

### 2) Configuration (Environment Variables)
Implement `app/settings.py` using a typed settings system (Pydantic settings). Required config:
- `OPENAI_API_KEY`
- `OPENAI_MODEL` (e.g., `gpt-4o-mini`), `OPENAI_EMBEDDINGS_MODEL` (e.g., `text-embedding-3-small`)
- `SERVICE_API_KEY` (API key required by callers)
- `ATLASSIAN_BASE_URL` (e.g., `https://your-domain.atlassian.net`)
- `ATLASSIAN_EMAIL`
- `ATLASSIAN_API_TOKEN`
- `CONFLUENCE_SPACE_KEYS` (comma-separated)
- `CONFLUENCE_CQL` (optional override CQL for runbook selection)
- `JIRA_PROJECT_KEYS` (comma-separated) and/or `JIRA_JSM_SERVICE_DESK_ID` (optional; depends on how you identify JSM scope)
- `INDEX_DIR` default `data/index`
- `CONFLUENCE_CACHE_DIR` default `data/confluence`
- `TOP_K` default `5`

Security constraints:
- Never log secrets.
- Avoid logging full ticket bodies by default; support opt-in debug logging via env var.

### 3) Atlassian Integrations

#### 3.1 Confluence Loader
Implement `/workspace/app/integrations/confluence_client.py`:
- Authenticate with Basic auth (`ATLASSIAN_EMAIL` + `ATLASSIAN_API_TOKEN`)
- Fetch runbook pages via Confluence REST API using CQL:
  - Filter by `space in (...)` AND (label = `runbook` OR title matches a pattern) if desired
  - Support pagination
- Normalize each page into a document record:
  - `id`, `title`, `url`, `space`, `updated_at`
  - Plain text body (convert storage format to text; keep a conservative HTML-to-text conversion)
- Cache fetched documents to disk under `data/confluence/`:
  - `pages.jsonl` for content
  - `sync_state.json` for last sync timestamp / cursor (if used)

#### 3.2 Jira Service Management Ticket Fetch
Implement `/workspace/app/integrations/jira_client.py`:
- Fetch a ticket by key/ID (summary, description, request type if available, comments optionally)
- Normalize into a `Ticket` domain object used by the triage layer

Note: The specific JSM endpoint differs between “Jira issue” and “JSM request”. The implementation will:
- Support Jira issue key lookup first (broad compatibility)
- Allow optional JSM request detail enrichment when fields are available (guarded by config)

### 4) RAG Indexing (FAISS) + Retrieval
Implement `/workspace/app/rag/indexing.py` and `/workspace/app/rag/retriever.py`:
- Text chunking:
  - Split on headings/paragraphs where possible, then enforce max chunk size (token/char-based)
  - Store metadata per chunk: `page_id`, `page_title`, `url`, `space`, `chunk_index`
- Embeddings:
  - Use OpenAI embeddings
- Vector store:
  - FAISS persisted under `data/index/`
  - Save alongside an `index_meta.json` containing:
    - embedding model name
    - chunking parameters
    - build timestamp
    - source fingerprint (e.g., hash of page ids + updated_at)

Index build flow:
- `/workspace/scripts/sync_confluence.py`: pulls Confluence pages into `data/confluence/pages.jsonl`
- `/workspace/scripts/build_index.py`: reads cached pages, chunks, embeds, writes FAISS index
- FastAPI startup:
  - Load existing FAISS index; if missing, return a clear error on triage calls instructing to run the index build step

### 5) Triage Agent (Classification + Draft Reply + Citations)
Implement `/workspace/app/triage/agent.py` as an orchestration layer:
- Inputs:
  - `Ticket` (id/key, subject, body, optional metadata)
- Steps:
  1) Retrieve top-k runbook chunks using the retriever
  2) Ask the LLM for structured triage output:
     - `priority`: `P0|P1|P2|P3`
     - `category`: e.g., `billing|bug|how_to|access|outage|other`
     - `team`: e.g., `support|billing|engineering|security|sre` (initial default set)
     - `confidence`: `0..1`
     - `draft_reply`: customer-facing response
     - `citations`: list of referenced runbook chunks/pages (with URLs)
  3) Enforce schema validity and confidence normalization

Prompting + grounding decisions:
- Always include retrieved snippets in-context with stable citation IDs.
- Instruct the model to cite only from provided snippets when referencing internal procedures.
- When retrieval returns nothing useful, the model must say so and produce a conservative draft reply requesting more information.

### 6) FastAPI Service
Implement `/workspace/app/main.py` and route modules:
- `POST /v1/triage`
  - Accepts either:
    - `ticket_text` (subject/body), or
    - `jira_key` (fetch from Jira, then triage)
- Enforce `X-API-Key: <SERVICE_API_KEY>` header for all endpoints.
- Response includes:
  - normalized ticket payload used
  - triage labels
  - draft reply
  - retrieved snippets + citations

Add:
- `GET /healthz` (no auth; minimal readiness)
- OpenAPI metadata: title, version, description, auth header usage notes

### 7) Tests
Use pytest to cover:
- Pydantic model validation (requests/responses)
- Confluence client CQL construction and pagination (HTTP mocked)
- Index build determinism on a small fixture corpus (no external calls)
- Agent orchestration behavior with LLM mocked (fixed outputs)
- API endpoint contract tests using FastAPI TestClient (auth required; error modes)

### 8) Local Runtime (Docker)
Deliver:
- `docker-compose.yml` with two services:
  - `api`: FastAPI/uvicorn, mounts `./data:/app/data`
  - (optional later) `indexer`: one-off container to run sync + build scripts
- `.env.example` + instructions in README for:
  1) Set env vars
  2) Run sync + build index
  3) Start API
  4) Try a sample `curl` call

## Assumptions & Decisions
- Primary ticket source is Jira Service Management; initial support is “fetch by Jira issue key”, with optional enrichment for JSM request endpoints as feasible.
- Runbooks are sourced from Confluence using CQL and cached locally before indexing.
- FAISS index is built offline (script) and loaded at API start; the API will not automatically rebuild the index.
- Auth is via a single static API key header for the FastAPI service; Jira/Confluence use Atlassian API token via env vars.
- Taxonomy is “Basic”: priority (P0–P3), category, routing team; these will be configured as a small fixed enum set initially and can be externalized later.

## Verification Steps
- Lint/import sanity: `python -m compileall app`
- Unit tests: `pytest -q`
- Local Docker run:
  - Build + start service with `docker compose up --build`
  - Run index build scripts (either locally in container or via an indexer service)
  - Smoke test:
    - `GET /healthz` returns 200
    - `POST /v1/triage` with `ticket_text` returns labels + draft reply + citations
    - `POST /v1/triage` with `jira_key` fetches from Jira and returns triage output

