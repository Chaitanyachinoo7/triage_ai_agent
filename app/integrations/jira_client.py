from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


@dataclass(frozen=True)
class JiraTicket:
    key: str
    summary: str
    description: str
    raw: dict[str, Any]


class JiraClient:
    def __init__(
        self,
        *,
        base_url: str,
        email: str,
        api_token: str,
        client: httpx.Client | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._auth = (email, api_token)
        self._client = client or httpx.Client(timeout=30)

    def close(self) -> None:
        self._client.close()

    def get_issue(self, key: str) -> JiraTicket:
        url = f"{self._base_url}/rest/api/3/issue/{key}"
        params = {
            "fields": "summary,description",
        }
        resp = self._client.get(url, params=params, auth=self._auth)
        resp.raise_for_status()
        payload = resp.json()
        fields = payload.get("fields") or {}
        summary = fields.get("summary") or ""
        description_raw = fields.get("description")
        description = adf_to_text(description_raw)
        return JiraTicket(key=str(payload.get("key") or key), summary=str(summary), description=description, raw=payload)


def adf_to_text(value: Any) -> str:
    parts: list[str] = []

    def walk(node: Any) -> None:
        if node is None:
            return
        if isinstance(node, str):
            parts.append(node)
            return
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if isinstance(node, dict):
            if node.get("type") == "text" and isinstance(node.get("text"), str):
                parts.append(node["text"])
                return
            content = node.get("content")
            if content is not None:
                walk(content)
                if node.get("type") in {"paragraph", "heading", "listItem"}:
                    parts.append("\n")
                return

    walk(value)
    text = "".join(parts)
    lines = [ln.strip() for ln in text.splitlines()]
    return "\n".join([ln for ln in lines if ln])

