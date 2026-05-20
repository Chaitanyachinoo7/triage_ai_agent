from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

import httpx
from bs4 import BeautifulSoup


@dataclass(frozen=True)
class ConfluencePage:
    id: str
    title: str
    url: str
    space_key: str
    updated_at: datetime | None
    text: str


class ConfluenceClient:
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

    def search_pages(self, *, space_keys: list[str], cql_override: str | None = None) -> list[ConfluencePage]:
        cql = cql_override or self._default_cql(space_keys)
        start = 0
        limit = 25
        pages: list[ConfluencePage] = []

        while True:
            url = f"{self._base_url}/wiki/rest/api/search"
            params = {
                "cql": cql,
                "limit": str(limit),
                "start": str(start),
                "expand": "content.body.storage,content.version,content.space,content._links",
            }
            resp = self._client.get(url, params=params, auth=self._auth)
            resp.raise_for_status()
            payload = resp.json()
            results = payload.get("results", [])
            for row in results:
                content = row.get("content") or {}
                page = self._parse_page(content)
                if page is not None:
                    pages.append(page)

            if payload.get("size", 0) < limit:
                break
            start += limit

        return pages

    def _default_cql(self, space_keys: list[str]) -> str:
        if space_keys:
            spaces = ",".join(f'"{s}"' for s in space_keys)
            return f'space in ({spaces}) and type=page and (label = "runbook" or title ~ "runbook")'
        return 'type=page and (label = "runbook" or title ~ "runbook")'

    def _parse_page(self, content: dict[str, Any]) -> ConfluencePage | None:
        page_id = content.get("id")
        title = content.get("title")
        if not page_id or not title:
            return None

        space_key = (content.get("space") or {}).get("key") or ""
        storage_value = (((content.get("body") or {}).get("storage") or {}).get("value")) or ""
        text = self._html_to_text(storage_value)

        webui = ((content.get("_links") or {}).get("webui")) or ""
        url = self._build_page_url(webui, page_id)

        updated_at = None
        version_when = ((content.get("version") or {}).get("when")) or None
        if isinstance(version_when, str):
            updated_at = self._parse_datetime(version_when)

        return ConfluencePage(
            id=str(page_id),
            title=str(title),
            url=url,
            space_key=str(space_key),
            updated_at=updated_at,
            text=text,
        )

    def _build_page_url(self, webui: str, page_id: str) -> str:
        if webui:
            if webui.startswith("/wiki/"):
                return f"{self._base_url}{webui}"
            if webui.startswith("/"):
                return f"{self._base_url}/wiki{webui}"
        return f"{self._base_url}/wiki/pages/viewpage.action?pageId={quote_plus(str(page_id))}"

    def _html_to_text(self, html: str) -> str:
        soup = BeautifulSoup(html or "", "lxml")
        for tag in soup(["script", "style"]):
            tag.decompose()
        text = soup.get_text("\n")
        lines = [ln.strip() for ln in text.splitlines()]
        return "\n".join([ln for ln in lines if ln])

    def _parse_datetime(self, value: str) -> datetime | None:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except Exception:
            return None

