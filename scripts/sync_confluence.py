from __future__ import annotations

import json
from pathlib import Path

from app.integrations.confluence_client import ConfluenceClient
from app.settings import get_settings


def main() -> None:
    settings = get_settings()
    cache_dir = Path(settings.confluence_cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = cache_dir / "pages.jsonl"

    client = ConfluenceClient(
        base_url=settings.atlassian_base_url,
        email=settings.atlassian_email,
        api_token=settings.atlassian_api_token,
    )
    try:
        pages = client.search_pages(
            space_keys=settings.confluence_space_key_list,
            cql_override=settings.confluence_cql or None,
        )
    finally:
        client.close()

    with out_path.open("w", encoding="utf-8") as f:
        for p in pages:
            record = {
                "id": p.id,
                "title": p.title,
                "url": p.url,
                "space_key": p.space_key,
                "updated_at": p.updated_at.isoformat() if p.updated_at else "",
                "text": p.text,
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Wrote {len(pages)} pages to {out_path}")


if __name__ == "__main__":
    main()

