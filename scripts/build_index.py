from __future__ import annotations

from pathlib import Path

from app.rag.indexing import build_and_save_faiss_index, read_jsonl
from app.settings import get_settings


def main() -> None:
    settings = get_settings()
    cache_dir = Path(settings.confluence_cache_dir)
    pages_path = cache_dir / "pages.jsonl"
    pages = read_jsonl(pages_path)
    if not pages:
        raise SystemExit(f"No pages found at {pages_path}. Run scripts/sync_confluence.py first.")

    meta = build_and_save_faiss_index(
        pages=pages,
        index_dir=Path(settings.index_dir),
        openai_api_key=settings.openai_api_key,
        embeddings_model=settings.openai_embeddings_model,
    )
    print(f"Built index at {settings.index_dir}")
    print(f"Source fingerprint: {meta.source_fingerprint}")


if __name__ == "__main__":
    main()

