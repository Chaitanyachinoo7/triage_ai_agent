from __future__ import annotations

from pathlib import Path

from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings


def load_faiss_vectorstore(*, index_dir: Path, openai_api_key: str, embeddings_model: str) -> FAISS:
    embeddings = OpenAIEmbeddings(model=embeddings_model, api_key=openai_api_key)
    return FAISS.load_local(str(index_dir), embeddings, allow_dangerous_deserialization=True)

