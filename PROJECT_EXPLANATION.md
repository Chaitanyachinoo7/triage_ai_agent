# Project Explanation — Support Triage AI Agent

## 1) What This Project Is (Big Picture)
This repository is a small, production-minded backend service that helps a support team triage incoming customer tickets. Given a ticket (either typed directly or fetched from Jira), the service:

1. Finds relevant internal “runbook” knowledge from Confluence using semantic search (RAG).
2. Asks an LLM to classify the ticket (priority, category, team) using that knowledge as grounding.
3. Generates a draft customer reply and returns citations pointing back to the runbook snippets it used.

The service is exposed as a FastAPI API with simple API-key authentication and is designed to run locally via Docker with a persisted FAISS index on disk.

## 2) Core Concepts (The Mental Model)

### 2.1 Ticket
A “ticket” is the input problem report. In this codebase a ticket has:
- A subject (short title)
- A body (longer text)
- A source identifier (“jira” or “direct”)
- Optional raw payload (e.g., the full Jira issue JSON)

See: [models.py](file:///workspace/app/models.py)

### 2.2 Runbook
A “runbook” is internal documentation that describes how support should handle common issues (procedures, checklists, troubleshooting steps). This project treats Confluence pages labeled or titled like “runbook” as the primary knowledge source.

See: [confluence_client.py](file:///workspace/app/integrations/confluence_client.py)

### 2.3 RAG (Retrieval-Augmented Generation)
RAG is a two-step pattern:
1. Retrieve: Find the most relevant knowledge snippets for the ticket.
2. Generate: Give those snippets to an LLM and ask it to answer/classify grounded in the snippets.

In this project:
- Retrieval is done with FAISS (a local vector index).
- Generation is done with an OpenAI chat model via LangChain.

See: [agent.py](file:///workspace/app/triage/agent.py)

### 2.4 Index (Why a Separate Build Step Exists)
Confluence pages are not embedded and indexed on every request. Instead, there is an offline flow:

1. Sync Confluence pages to a local cache file (`data/confluence/pages.jsonl`).
2. Build a FAISS index from that cache into `data/index/`.
3. The API loads the existing index at startup and uses it for retrieval.

This keeps API requests fast and predictable and avoids embedding costs during normal operation.

See: [sync_confluence.py](file:///workspace/scripts/sync_confluence.py), [build_index.py](file:///workspace/scripts/build_index.py), [indexing.py](file:///workspace/app/rag/indexing.py)

## 3) Tech Stack (What’s Used and Why)

### 3.1 Runtime Language and Packaging
- Python service layout under `app/`
- Dependency management via `requirements.txt` and `requirements-dev.txt`

See: [requirements.txt](file:///workspace/requirements.txt), [requirements-dev.txt](file:///workspace/requirements-dev.txt)

### 3.2 API Framework
- FastAPI for the web service, request validation, and OpenAPI documentation
- Uvicorn as the ASGI server

See: [main.py](file:///workspace/app/main.py)

### 3.3 Configuration
- `pydantic-settings` reads environment variables (and `.env`) into a typed `Settings` object

See: [settings.py](file:///workspace/app/settings.py), [.env.example](file:///workspace/.env.example)

### 3.4 Atlassian Integrations
- `httpx` for HTTP requests
- Confluence REST API search endpoint to fetch pages with storage-format content expanded
- Jira REST API v3 issue endpoint to fetch summary and description

See: [confluence_client.py](file:///workspace/app/integrations/confluence_client.py), [jira_client.py](file:///workspace/app/integrations/jira_client.py)

### 3.5 Retrieval and LLM Orchestration
- LangChain wrappers for:
  - Embeddings: `OpenAIEmbeddings`
  - Chat completion: `ChatOpenAI`
  - Vector store: `langchain_community.vectorstores.FAISS`
  - Chunking: `RecursiveCharacterTextSplitter`
- FAISS (CPU) for local similarity search

See: [indexing.py](file:///workspace/app/rag/indexing.py), [retriever.py](file:///workspace/app/rag/retriever.py), [agent.py](file:///workspace/app/triage/agent.py)

### 3.6 Parsing/Normalization Utilities
- BeautifulSoup + lxml to turn Confluence HTML into plain text
- A small ADF (Atlassian Document Format) walker to convert Jira’s rich-text description into plain text

See: [confluence_client.py](file:///workspace/app/integrations/confluence_client.py), [jira_client.py](file:///workspace/app/integrations/jira_client.py)

### 3.7 Dev Tooling and Tests
- pytest for tests
- FastAPI TestClient used for simple API contract/auth checks

See: [tests](file:///workspace/tests)

## 4) Repository Layout (Step-by-Step Tour)
Use this section like a guided walkthrough.

### 4.1 `app/` — The Application Package
- `app/main.py`: HTTP API entrypoint and app startup lifecycle.
- `app/settings.py`: configuration definitions.
- `app/models.py`: request/response models and enums.

Subpackages:
- `app/integrations/`: clients for external systems (Confluence, Jira).
- `app/rag/`: indexing and vectorstore loading.
- `app/triage/`: the orchestration logic that ties retrieval + LLM together.

### 4.2 `scripts/` — Offline Data Preparation
- `scripts/sync_confluence.py`: downloads runbook pages and writes `pages.jsonl`.
- `scripts/build_index.py`: reads `pages.jsonl`, chunks text, creates embeddings, saves FAISS index.

### 4.3 `data/` — Persisted Runtime State (Local Only)
This folder is intentionally not committed and is ignored by Docker builds:
- `data/confluence/pages.jsonl`: cached pages
- `data/index/`: FAISS index files + `index_meta.json`

See: [.dockerignore](file:///workspace/.dockerignore)

### 4.4 `tests/` — Validation
The tests focus on correctness of:
- Request model validation
- ADF-to-text conversion
- API auth behavior and “index missing” behavior

See: [test_models.py](file:///workspace/tests/test_models.py), [test_jira_adf.py](file:///workspace/tests/test_jira_adf.py), [test_api_auth.py](file:///workspace/tests/test_api_auth.py)

## 5) End-to-End Workflows (How Everything Runs)

### 5.1 Workflow A — Build/Refresh the Runbook Index
This is the “prepare knowledge” workflow.

Step 1: Configure environment
1. Copy `.env.example` to `.env`.
2. Fill in Atlassian and OpenAI credentials.
3. Set `CONFLUENCE_SPACE_KEYS` and optionally `CONFLUENCE_CQL` if you want precise filtering.

See: [.env.example](file:///workspace/.env.example), [settings.py](file:///workspace/app/settings.py)

Step 2: Sync Confluence runbooks to disk
1. Run `python scripts/sync_confluence.py`.
2. The script calls `ConfluenceClient.search_pages(...)`.
3. Each result page is normalized into a JSON record with `id/title/url/space_key/updated_at/text`.
4. The records are written line-by-line into `data/confluence/pages.jsonl`.

See: [sync_confluence.py](file:///workspace/scripts/sync_confluence.py), [ConfluenceClient.search_pages](file:///workspace/app/integrations/confluence_client.py#L38-L66)

Step 3: Build the FAISS index from cached pages
1. Run `python scripts/build_index.py`.
2. The script reads `pages.jsonl`.
3. The text is chunked into smaller pieces using `RecursiveCharacterTextSplitter`.
4. Each chunk is embedded with `OpenAIEmbeddings`.
5. FAISS is created from those vectors and saved to `data/index/`.
6. `index_meta.json` is written so you can identify what was built (model, chunk sizes, source fingerprint).

See: [build_index.py](file:///workspace/scripts/build_index.py), [build_and_save_faiss_index](file:///workspace/app/rag/indexing.py#L81-L104)

### 5.2 Workflow B — Start the API
This is the “serve triage requests” workflow.

Step 1: Start the server
- Local: `uvicorn app.main:app --reload --port 8000`
- Docker: `docker compose up --build`

See: [README.md](file:///workspace/README.md), [Dockerfile](file:///workspace/Dockerfile), [docker-compose.yml](file:///workspace/docker-compose.yml)

Step 2: What happens during startup (lifespan)
1. `get_settings()` loads environment configuration.
2. A `JiraClient` is created and stored on `app.state`.
3. If `INDEX_DIR` exists, the FAISS index is loaded from disk.
4. If the index loads, a `SupportTriageAgent` is created and stored on `app.state`.

If the index directory does not exist, the API still starts, but triage requests will return a 503 telling you to build the index first.

See: [lifespan](file:///workspace/app/main.py#L24-L60), [triage endpoint](file:///workspace/app/main.py#L70-L110)

### 5.3 Workflow C — Triage a Ticket via the API
This is the “single request” workflow.

Step 1: Call `POST /v1/triage`
You must pass:
- An API key header: `X-API-Key: <SERVICE_API_KEY>`
- Exactly one of:
  - `{"jira_key": "ABC-123"}`
  - `{"ticket": {"subject": "...", "body": "..."}}`

See: [TriageRequest](file:///workspace/app/models.py#L38-L46), [require_api_key](file:///workspace/app/main.py#L15-L21)

Step 2: Convert input into a normalized internal `Ticket`
There are two routes:
- Jira route:
  1. The server calls `JiraClient.get_issue(key)`.
  2. Jira description is converted from ADF to plain text.
  3. A `Ticket` is created with `source="jira"` and `raw` containing Jira JSON.
- Direct route:
  1. The server uses the provided subject/body.
  2. A `Ticket` is created with `source="direct"` and `raw=None`.

See: [JiraClient.get_issue](file:///workspace/app/integrations/jira_client.py#L17-L46), [Ticket](file:///workspace/app/models.py#L49-L55), [triage](file:///workspace/app/main.py#L79-L93)

Step 3: Retrieve runbook snippets
1. The agent concatenates subject and body into a single query.
2. FAISS runs `similarity_search(query, k=TOP_K)`.
3. The top results are turned into `RetrievedSnippet` objects with stable IDs `S1`, `S2`, ... so the LLM can cite them.

See: [SupportTriageAgent.retrieve](file:///workspace/app/triage/agent.py#L37-L52)

Step 4: Ask the LLM for structured output
1. The agent builds a system instruction: classify + draft reply + cite snippet IDs.
2. The agent builds a human message containing:
  - Ticket subject/body
  - The retrieved runbook snippet blocks
3. The model is invoked with a structured output schema (`LLMTriageOutput`).
4. The result is converted into `TriageLabels` + `draft_reply` + `citation_ids`.

See: [LLMTriageOutput](file:///workspace/app/triage/agent.py#L13-L20), [SupportTriageAgent.triage](file:///workspace/app/triage/agent.py#L53-L63), [_build_messages](file:///workspace/app/triage/agent.py#L65-L87)

Step 5: Build citations in the API response
1. The API matches each returned citation ID (like `S2`) back to the retrieved snippet list.
2. It produces a `Citation` object including:
  - snippet_id
  - page_title
  - url
  - an excerpt (first 500 chars)

See: [Citation](file:///workspace/app/models.py#L64-L69), [citation construction](file:///workspace/app/main.py#L94-L103)

## 6) Configuration Reference (What Each Variable Does)
These values live in `.env` (or environment variables in Docker).

- `OPENAI_API_KEY`: used for both embeddings (index build/load usage) and chat completions (triage).
- `OPENAI_MODEL`: model used for triage classification and draft reply generation.
- `OPENAI_EMBEDDINGS_MODEL`: model used to embed runbook chunks for FAISS.
- `SERVICE_API_KEY`: required API key callers must send in `X-API-Key`.
- `ATLASSIAN_BASE_URL`: your Jira/Confluence base domain (e.g., `https://your-domain.atlassian.net`).
- `ATLASSIAN_EMAIL`: Atlassian account email for API authentication.
- `ATLASSIAN_API_TOKEN`: Atlassian API token for API authentication.
- `CONFLUENCE_SPACE_KEYS`: comma-separated list of Confluence space keys to search.
- `CONFLUENCE_CQL`: optional full override of the CQL query used for page search.
- `INDEX_DIR`: where `data/index/` will be written and loaded from.
- `CONFLUENCE_CACHE_DIR`: where the Confluence cache JSONL file is written.
- `TOP_K`: number of snippets retrieved per ticket.

See: [Settings](file:///workspace/app/settings.py#L8-L38), [.env.example](file:///workspace/.env.example)

## 7) Security and Operational Notes (Practical Reality)
- The API is protected by a single shared secret (`SERVICE_API_KEY`) and returns 401 when missing/incorrect.
- Jira/Confluence credentials and OpenAI key are expected to be provided via environment variables and are not stored in code.
- The service will start without a vector index but will refuse triage requests until the index is built, to avoid “silent low-quality” behavior.

See: [require_api_key](file:///workspace/app/main.py#L15-L21), [503 when index missing](file:///workspace/app/main.py#L72-L77)

## 8) How to Extend This Codebase (Common Next Steps)
If you want to evolve this into a more complete triage product, typical steps are:

1. Improve Confluence selection:
   - refine CQL, add label conventions, filter by last updated time.
2. Add ticket enrichment:
   - fetch comments, request type, components, or custom fields from Jira.
3. Add observability:
   - structured logs, request tracing, metrics, and error reporting.
4. Add safer index handling:
   - version the index, verify `index_meta.json` against embeddings model, and reject incompatible indexes.
5. Add a feedback loop:
   - store triage outputs, human corrections, and use them to refine prompts/taxonomy.

## 9) Quick “Read This First” Checklist
If you are new to the repo and want to understand it quickly:

1. Read the API entrypoint: [main.py](file:///workspace/app/main.py)
2. Understand request/response shapes: [models.py](file:///workspace/app/models.py)
3. Understand the triage logic: [agent.py](file:///workspace/app/triage/agent.py)
4. Understand indexing: [indexing.py](file:///workspace/app/rag/indexing.py)
5. Understand external IO: [confluence_client.py](file:///workspace/app/integrations/confluence_client.py) and [jira_client.py](file:///workspace/app/integrations/jira_client.py)

