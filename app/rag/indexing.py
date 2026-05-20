from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass(frozen=True)
class IndexBuildMeta:
    embeddings_model: str
    chunk_size: int
    chunk_overlap: int
    built_at: str
    source_fingerprint: str


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    if not path.exists():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        records.append(json.loads(line))
    return records


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def build_documents(
    pages: list[dict[str, Any]],
    *,
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    docs: list[Document] = []

    for page in pages:
        text = (page.get("text") or "").strip()
        if not text:
            continue
        meta_base = {
            "page_id": str(page.get("id") or ""),
            "page_title": str(page.get("title") or ""),
            "url": str(page.get("url") or ""),
            "space_key": str(page.get("space_key") or ""),
            "updated_at": str(page.get("updated_at") or ""),
        }
        chunks = splitter.split_text(text)
        for idx, chunk in enumerate(chunks):
            meta = dict(meta_base)
            meta["chunk_index"] = idx
            docs.append(Document(page_content=chunk, metadata=meta))

    return docs


def source_fingerprint(pages: list[dict[str, Any]]) -> str:
    h = hashlib.sha256()
    for page in sorted(pages, key=lambda p: str(p.get("id") or "")):
        h.update(str(page.get("id") or "").encode("utf-8"))
        h.update(b":")
        h.update(str(page.get("updated_at") or "").encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def build_and_save_faiss_index(
    *,
    pages: list[dict[str, Any]],
    index_dir: Path,
    openai_api_key: str,
    embeddings_model: str,
    chunk_size: int = 1200,
    chunk_overlap: int = 150,
) -> IndexBuildMeta:
    docs = build_documents(pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    embeddings = OpenAIEmbeddings(model=embeddings_model, api_key=openai_api_key)
    store = FAISS.from_documents(docs, embedding=embeddings)
    index_dir.mkdir(parents=True, exist_ok=True)
    store.save_local(str(index_dir))

    meta = IndexBuildMeta(
        embeddings_model=embeddings_model,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        built_at=datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
        source_fingerprint=source_fingerprint(pages),
    )
    write_json(index_dir / "index_meta.json", meta.__dict__)
    return meta

