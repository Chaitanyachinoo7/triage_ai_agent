from __future__ import annotations

from typing import Sequence

from langchain_community.vectorstores import FAISS
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.models import Category, Priority, RetrievedSnippet, Team, Ticket, TriageLabels


class LLMTriageOutput(BaseModel):
    priority: Priority
    category: Category
    team: Team
    confidence: float = Field(ge=0.0, le=1.0)
    draft_reply: str
    citation_ids: list[str] = Field(default_factory=list)


class SupportTriageAgent:
    def __init__(
        self,
        *,
        vectorstore: FAISS,
        openai_api_key: str,
        model: str,
        top_k: int,
    ) -> None:
        self._vectorstore = vectorstore
        self._top_k = top_k
        self._llm = ChatOpenAI(model=model, temperature=0, api_key=openai_api_key).with_structured_output(
            LLMTriageOutput
        )

    def retrieve(self, ticket: Ticket) -> list[RetrievedSnippet]:
        query = f"{ticket.subject}\n\n{ticket.body}".strip()
        docs = self._vectorstore.similarity_search(query, k=self._top_k)
        snippets: list[RetrievedSnippet] = []
        for idx, doc in enumerate(docs, start=1):
            meta = doc.metadata or {}
            snippets.append(
                RetrievedSnippet(
                    snippet_id=f"S{idx}",
                    page_title=str(meta.get("page_title") or ""),
                    url=str(meta.get("url") or ""),
                    text=doc.page_content,
                )
            )
        return snippets

    def triage(self, ticket: Ticket) -> tuple[TriageLabels, str, list[str], list[RetrievedSnippet]]:
        snippets = self.retrieve(ticket)
        messages = self._build_messages(ticket, snippets)
        out: LLMTriageOutput = self._llm.invoke(messages)
        labels = TriageLabels(
            priority=out.priority,
            category=out.category,
            team=out.team,
            confidence=out.confidence,
        )
        return labels, out.draft_reply, out.citation_ids, snippets

    def _build_messages(self, ticket: Ticket, snippets: Sequence[RetrievedSnippet]) -> list:
        system = SystemMessage(
            content=(
                "You are a support triage assistant. "
                "Classify the ticket and produce a helpful draft reply. "
                "Use provided runbook snippets as grounding. "
                "When referencing internal procedures, cite only from snippets by returning their snippet IDs."
            )
        )

        snippet_block = "\n\n".join(
            f"{s.snippet_id}\nTITLE: {s.page_title}\nURL: {s.url}\nTEXT:\n{s.text}" for s in snippets
        )
        human = HumanMessage(
            content=(
                f"TICKET SUBJECT:\n{ticket.subject}\n\n"
                f"TICKET BODY:\n{ticket.body}\n\n"
                "RUNBOOK SNIPPETS:\n"
                f"{snippet_block if snippet_block else '(none)'}\n\n"
                "Return conservative guidance when the snippets are missing or insufficient."
            )
        )
        return [system, human]

