from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, status

from app.integrations.jira_client import JiraClient
from app.models import Citation, Ticket, TicketText, TriageRequest, TriageResponse
from app.rag.retriever import load_faiss_vectorstore
from app.settings import Settings, get_settings
from app.triage.agent import SupportTriageAgent


def require_api_key(
    request: Request, x_api_key: str | None = Header(default=None, alias="X-API-Key")
) -> str:
    settings: Settings = request.app.state.settings
    if not x_api_key or x_api_key != settings.service_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    return x_api_key


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    jira_client = JiraClient(
        base_url=settings.atlassian_base_url,
        email=settings.atlassian_email,
        api_token=settings.atlassian_api_token,
    )

    vectorstore = None
    index_dir = Path(settings.index_dir)
    if index_dir.exists():
        vectorstore = load_faiss_vectorstore(
            index_dir=index_dir,
            openai_api_key=settings.openai_api_key,
            embeddings_model=settings.openai_embeddings_model,
        )

    agent = None
    if vectorstore is not None:
        agent = SupportTriageAgent(
            vectorstore=vectorstore,
            openai_api_key=settings.openai_api_key,
            model=settings.openai_model,
            top_k=settings.top_k,
        )

    app.state.settings = settings
    app.state.jira_client = jira_client
    app.state.agent = agent

    try:
        yield
    finally:
        jira_client.close()


app = FastAPI(title="Support Triage AI Agent", version="0.1.0", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/triage", response_model=TriageResponse, dependencies=[Depends(require_api_key)])
def triage(req: TriageRequest) -> TriageResponse:
    agent: SupportTriageAgent | None = app.state.agent
    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector index not available. Run scripts/sync_confluence.py and scripts/build_index.py first.",
        )

    if req.jira_key is not None:
        jira_ticket = app.state.jira_client.get_issue(req.jira_key)
        ticket = Ticket(
            source="jira",
            id=jira_ticket.key,
            subject=jira_ticket.summary,
            body=jira_ticket.description,
            raw=jira_ticket.raw,
        )
    else:
        if req.ticket is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Missing ticket")
        t: TicketText = req.ticket
        ticket = Ticket(source="direct", id="direct", subject=t.subject, body=t.body, raw=None)

    labels, draft_reply, citation_ids, retrieved = agent.triage(ticket)
    citations: list[Citation] = []
    snippet_by_id = {s.snippet_id: s for s in retrieved}
    for cid in citation_ids:
        s = snippet_by_id.get(cid)
        if s is None:
            continue
        excerpt = s.text[:500]
        citations.append(Citation(snippet_id=s.snippet_id, page_title=s.page_title, url=s.url, excerpt=excerpt))

    return TriageResponse(
        ticket=ticket,
        labels=labels,
        draft_reply=draft_reply,
        retrieved=retrieved,
        citations=citations,
    )
