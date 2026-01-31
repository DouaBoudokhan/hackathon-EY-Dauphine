from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .config import OllamaConfig, RAGPaths
from .faiss_store import FaissVectorStore
from .ollama_client import OllamaClient
from .types import RetrievedChunk


TOP_K = 2


@dataclass(frozen=True)
class Answer:
    text: str
    contexts: List[RetrievedChunk]


def _format_contexts(chunks: List[RetrievedChunk], *, max_chars_each: int = 1200) -> str:
    parts: List[str] = []
    for i, rc in enumerate(chunks, start=1):
        c = rc.chunk
        snippet = c.text.strip()
        if len(snippet) > max_chars_each:
            snippet = snippet[: max_chars_each - 1] + "…"
        src = c.metadata.get("path") or "unknown"
        parts.append(f"[Source {i}] {src}\n{snippet}\n")
    return "\n".join(parts).strip()


def answer_question(
    *,
    question: str,
    paths: RAGPaths,
    ollama: OllamaConfig,
) -> Answer:
    client = OllamaClient(base_url=ollama.base_url)
    store = FaissVectorStore.load(index_path=paths.faiss_index_path, meta_path=paths.meta_path)

    q_emb = client.embed(model=ollama.embed_model, text=question)
    retrieved = store.search(q_emb, top_k=TOP_K)

    ctx = _format_contexts(retrieved)
    system = (
        "You are a helpful assistant for Tunisian insurance regulations. "
        "Answer using ONLY the provided sources. If the sources do not contain the answer, say you don't know. "
        "Cite sources as [Source 1], [Source 2], etc."
    )
    user = f"Question: {question}\n\nSources:\n{ctx}\n\nAnswer in Arabic."

    text = client.chat(
        model=ollama.llm_model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        options={"temperature": 0.2},
    )

    return Answer(text=text.strip(), contexts=retrieved)


def retrieve_only(
    *,
    question: str,
    paths: RAGPaths,
    ollama: OllamaConfig,
) -> List[RetrievedChunk]:
    client = OllamaClient(base_url=ollama.base_url)
    store = FaissVectorStore.load(index_path=paths.faiss_index_path, meta_path=paths.meta_path)
    q_emb = client.embed(model=ollama.embed_model, text=question)
    return store.search(q_emb, top_k=TOP_K)
