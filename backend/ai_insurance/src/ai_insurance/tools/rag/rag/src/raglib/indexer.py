from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .chunking import chunk_documents
from .config import OllamaConfig, RAGPaths
from .faiss_store import FaissVectorStore, to_numpy
from .ingest import load_documents_from_readmes
from .ollama_client import OllamaClient
from .types import Chunk


@dataclass(frozen=True)
class IndexStats:
    docs: int
    chunks: int
    dim: int


def build_index(
    *,
    paths: RAGPaths,
    ollama: OllamaConfig,
    max_chars: int = 1200,
    overlap_chars: int = 200,
    dry_run: bool = False,
) -> IndexStats:
    docs = list(load_documents_from_readmes(paths.docs_root))
    chunks: List[Chunk] = list(
        chunk_documents(docs, max_chars=max_chars, overlap_chars=overlap_chars)
    )

    if dry_run:
        return IndexStats(docs=len(docs), chunks=len(chunks), dim=0)

    client = OllamaClient(base_url=ollama.base_url)
    vectors: List[List[float]] = []

    for i, c in enumerate(chunks, start=1):
        emb = client.embed(model=ollama.embed_model, text=c.text)
        if not emb:
            raise RuntimeError(
                f"Empty embedding from Ollama for chunk {i}/{len(chunks)}. "
                f"Check model '{ollama.embed_model}' is pulled and Ollama is running."
            )
        vectors.append(emb)

    mat, dim = to_numpy(vectors)
    store = FaissVectorStore(dim=dim)
    store.build(mat, chunks)

    paths.index_dir.mkdir(parents=True, exist_ok=True)
    store.save(index_path=paths.faiss_index_path, meta_path=paths.meta_path)

    return IndexStats(docs=len(docs), chunks=len(chunks), dim=dim)
