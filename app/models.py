from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, model_validator


class Priority(StrEnum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class Category(StrEnum):
    billing = "billing"
    bug = "bug"
    how_to = "how_to"
    access = "access"
    outage = "outage"
    other = "other"


class Team(StrEnum):
    support = "support"
    billing = "billing"
    engineering = "engineering"
    security = "security"
    sre = "sre"


class TicketText(BaseModel):
    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)


class TriageRequest(BaseModel):
    jira_key: str | None = None
    ticket: TicketText | None = None

    @model_validator(mode="after")
    def validate_one_of(self) -> "TriageRequest":
        if (self.jira_key is None) == (self.ticket is None):
            raise ValueError("Provide exactly one of jira_key or ticket")
        return self


class Ticket(BaseModel):
    source: str
    id: str
    subject: str
    body: str
    raw: dict[str, Any] | None = None


class RetrievedSnippet(BaseModel):
    snippet_id: str
    page_title: str
    url: str
    text: str


class Citation(BaseModel):
    snippet_id: str
    page_title: str
    url: str
    excerpt: str


class TriageLabels(BaseModel):
    priority: Priority
    category: Category
    team: Team
    confidence: float = Field(ge=0.0, le=1.0)


class TriageResponse(BaseModel):
    ticket: Ticket
    labels: TriageLabels
    draft_reply: str
    retrieved: list[RetrievedSnippet]
    citations: list[Citation]

